#!/usr/bin/env python3
"""Tests for the desktop pet. No display and no D-Bus: the brain and the
settings are plain Python."""
import json
import os
import random
import re
import sys
import tempfile
import unittest
import unittest.mock
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt6.QtGui import QImage  # noqa: E402

from mazewallpaper.core import paths, settings  # noqa: E402
from mazewallpaper.gui.i18n import STRINGS  # noqa: E402
from mazewallpaper.pet.brain import CALM, FOOD, NORMAL, PLAYFUL, Pet, Seg, Win, World  # noqa: E402
from mazewallpaper.pet.hobbies import HOBBIES, SCENES  # noqa: E402
from mazewallpaper.pet.stern import OWN  # noqa: E402
from mazewallpaper.pet.signals import Effort, GuardAlerts, Privacy  # noqa: E402

DATA = ROOT / "mazewallpaper" / "data" / "pets"
MANIFEST = json.loads((DATA / "pets.json").read_text())


def pet(character="penguin", seed=1, **world) -> Pet:
    p = Pet(character, 3, World(1920, 1080, **world), random.Random(seed))
    run(p, 3)
    return p


def run(p: Pet, seconds: float, until=None, each=None) -> bool:
    end = p.clock + seconds
    while p.clock < end:
        p.update(p.delay_ms() / 1000)
        if each:
            each(p)
        if until and until(p):
            return True
    return False


def click(p: Pet) -> None:
    p.press(p.x, p.y - 40)
    p.release(p.x, p.y - 40)


class Life(unittest.TestCase):
    def test_never_boring_never_lost(self):
        wins = [Win("a", 300, 400, 700, 500), Win("b", 800, 250, 900, 600)]
        for character in settings.PET_CHARACTERS:
            for above in (False, True):
                for activity in (CALM, NORMAL, PLAYFUL):
                    p = pet(character, windows=wins, above=above, activity=activity)
                    acts, still = set(), [0.0, None, 0.0]

                    def check(p):
                        self.assertTrue(0 <= p.x <= 1920 and p.y <= 1081, (p.x, p.y, p.act))
                        self.assertLess(p.frame(MANIFEST["animations"]), MANIFEST["animations"][p.anim]["frames"])
                        acts.add(p.act)
                        key = (round(p.x), p.anim)
                        still[2] = still[2] + p.delay_ms() / 1000 if key == still[1] and p.act != "sleep" else 0
                        still[1], still[0] = key, max(still[0], still[2])
                        if int(p.clock) % 20 == 0:
                            p.cursor(p.rng.uniform(0, 1920), 500)
                    run(p, 400, each=check)
                    with self.subTest(character=character, above=above, activity=activity):
                        self.assertGreater(len(acts), 7)
                        self.assertLess(still[0], 90)

    def test_sleeps_while_the_user_is_away(self):
        p = pet()
        run(p, 620)
        slept = [0.0]
        run(p, 600, each=lambda p: slept.__setitem__(0, slept[0] + (p.act == "sleep") * p.delay_ms() / 1000))
        self.assertGreater(slept[0], 200)

    def test_dances_to_music(self):
        p = pet()
        p.world.music = True
        self.assertTrue(run(p, 30, until=lambda p: p.act == "dance"))


class Windows(unittest.TestCase):
    def test_climbs_windows_only_when_allowed(self):
        w = [Win("a", 500, 500, 800, 400)]
        self.assertTrue(run(pet(windows=w, above=True, activity=PLAYFUL), 200,
                            until=lambda p: p.ground and p.ground.id == "a"))
        self.assertFalse(run(pet(windows=w, above=False, activity=PLAYFUL), 200,
                             until=lambda p: p.ground and p.ground.id == "a"))

    def test_gets_up_there_by_climbing(self):
        p = pet(above=True, activity=PLAYFUL)               # on the floor
        p.world.windows = [Win("a", 500, 500, 800, 400)]
        acts = set()
        self.assertTrue(run(p, 200, until=lambda p: p.ground and p.ground.id == "a", each=lambda p: acts.add(p.act)))
        self.assertIn("climb", acts)
        p.world.windows = []
        run(p, 2)
        self.assertEqual(p.ground.id, "")

    def on_window(self):
        p = pet(windows=[Win("a", 200, 500, 1400, 400)], above=True)
        p.x, p.y, p.vy = 900, 480, 100
        p.ground = None
        p.start("air", anim="fall")
        self.assertTrue(run(p, 2, until=lambda p: p.ground and p.ground.id == "a"))
        return p

    def test_rides_a_moving_window(self):
        p = self.on_window()
        x = p.x
        p.world.windows = [Win("a", 260, 460, 1400, 400)]
        p.update(0.01)
        self.assertEqual(p.y, 460)
        self.assertAlmostEqual(p.x, x + 60, delta=8)

    def test_falls_when_the_window_closes(self):
        p = self.on_window()
        p.world.windows = []
        run(p, 2)
        self.assertEqual(p.ground.id, "")

    def test_does_not_stand_on_a_covered_edge(self):
        p = pet(windows=[Win("top", 0, 300, 1920, 700), Win("under", 200, 500, 800, 300)], above=True)
        self.assertNotIn("under", [s.id for s in p.segments()])

    def test_stands_on_a_bottom_panel_not_a_top_one(self):
        p = pet(windows=[Win("bottom", 0, 1036, 1920, 44, dock=True), Win("top", 0, 0, 1920, 44, dock=True)])
        run(p, 5)
        self.assertEqual([s.id for s in p.segments()], ["", "bottom"])
        self.assertEqual(p.ground.id, "bottom")

    def test_rests_while_nobody_can_see_it(self):
        for w in (Win("max", 0, 0, 1920, 1080), Win("film", 0, 0, 1920, 1080, full=True)):
            p = pet(windows=[w])
            run(p, 10)
            self.assertTrue(p.paused)
            self.assertGreaterEqual(p.delay_ms(), 1000)
            p.world.windows = []
            self.assertTrue(run(p, 20, until=lambda p: p.act not in ("sleep", "stretch")))


class WindowPlay(unittest.TestCase):
    """Each trick is started by hand, so that no dice decide what is tested."""

    def on(self, character="penguin", active=False, **kw):
        w = Win("a", 400, 400, 900, 500, active=active)
        p = pet(character, above=True)
        p.world.windows = [w]
        p.update(0.01)
        p.x, p.y = 800, 400
        p._attach(next(s for s in p.segments() if s.id == "a"))
        p.start("idle", 1)
        return p, w

    def move(self, p, w, dx, dy=0):
        w = replace(w, x=w.x + dx, y=w.y + dy)
        p.world.windows = [w]
        p.update(0.016)
        return w

    def test_every_trick_happens_by_itself(self):
        for character, trick in (("penguin", "slide"), ("robot", "holo"), ("mino", "yarn"), ("minotaur", "aim"), ("shade", "lurk")):
            p, w = self.on(character)
            p.world.windows = [replace(w, y=600, h=440)]
            seen = set()

            def note(p):
                seen.add(p.act)
                if int(p.clock) % 20 == 0:
                    p.cursor(1800, 100)
            run(p, 1500, each=note)
            sits = set() if character in OWN else {"dangle"}         # the grave ones do not swing their legs
            self.assertLessEqual({"lurk", "climb", trick} | sits, seen, character)

    def test_holds_on_and_is_shaken_off(self):
        p, w = self.on()
        x = p.x
        for _ in range(6):
            w = self.move(p, w, 25)
        self.assertEqual(p.act, "cling")
        self.assertAlmostEqual(p.x, x + 150, delta=1)
        for i in range(14):
            w = self.move(p, w, 60 * (-1) ** (i // 2))
        self.assertIsNone(p.ground)
        self.assertTrue(run(p, 3, until=lambda p: p.act == "dizzy"))

    def test_slow_dragging_is_no_drama(self):
        p, w = self.on()
        for _ in range(30):
            w = self.move(p, w, 4)
        self.assertNotIn(p.act, ("cling", "air"))

    def test_hangs_in_the_air_before_falling(self):
        p, _ = self.on()
        p.world.windows = []
        p.update(0.016)
        self.assertEqual(p.act, "gasp")
        y = p.y
        run(p, 0.5)
        self.assertEqual(p.y, y)
        run(p, 2)
        self.assertEqual(p.ground.id, "")

    def test_knocks_on_a_new_window(self):
        p = pet(above=True)
        p.start("idle", 5)
        p.cursor(0, 0)
        p.world.windows = [Win("new", 300, 300, 1300, 740)]
        p.update(0.01)
        self.assertEqual(p.act, "surprise")
        self.assertTrue(run(p, 40, until=lambda p: p.act == "knock"))
        # A whole desktop appearing at once is not one.
        p = pet(above=True)
        p.start("idle", 5)
        p.world.windows = [Win("1", 300, 300, 900, 700), Win("2", 500, 300, 900, 700)]
        p.update(0.01)
        self.assertEqual(p.act, "idle")

    def test_hides_behind_and_comes_back(self):
        p, w = self.on()
        p._begin_lurk(w)
        spots = set()

        def look(p):
            if p.act != "lurk":
                return
            c = p.clip()
            spots.add(p._lurk["side"])
            inside = (w.x + 5, w.y + 200)
            self.assertFalse(c[0] <= inside[0] <= c[0] + c[2] and c[1] <= inside[1] <= c[1] + c[3])
            self.assertFalse(p.hits(w.x + 200, w.y + 200))
        self.assertTrue(run(p, 40, until=lambda p: p.act == "happy", each=look))
        self.assertEqual((p.ground.id, p.y), ("a", 400))
        self.assertIsNone(p.clip())

    def test_hiding_place_closed(self):
        p, w = self.on()
        p._begin_lurk(w)
        run(p, 1)
        p.world.windows = []
        run(p, 3)
        self.assertEqual(p.ground.id, "")

    def test_penguin_slides_and_stays_on_its_window(self):
        p, w = self.on("penguin")
        self.assertTrue(p._slide_way())
        for way in p._slide_way():
            p.x, p.facing = 850, way
            p.start("slide", 1.1, then="cheer")
            x = p.x
            self.assertTrue(run(p, 3, until=lambda p: p.act == "happy"))
            self.assertAlmostEqual((p.x - x) * way, 92 * p.scale, delta=8 * p.scale)
            self.assertEqual(p.ground.id, "a")

    def test_minotaur_bumps(self):
        p, w = self.on("minotaur")
        p.world.windows = [w := Win("a", 700, 500, 700, 560)]
        p.x, p.y, p.ground = 400, 1080, None
        p.start("air", anim="fall")
        run(p, 1)
        self.assertIn(("a", -1), p._rammable())
        p._begin_ram("a", -1)
        self.assertTrue(run(p, 20, until=lambda p: p.bumps))
        self.assertEqual(p.bumps, [("a", 1, 0)])
        # Never the window somebody is working in.
        p.world.windows = [replace(w, active=True)]
        p.start("idle", 1)
        self.assertEqual(p._rammable(), [])
        p.bumps.clear()
        p._bump("a", 1, 0)
        self.assertEqual(p.bumps, [])

    def test_minotaur_stomps_where_it_stands(self):
        p, w = self.on("minotaur")
        p._do_window("stomp")
        self.assertTrue(run(p, 3, until=lambda p: p.bumps))
        self.assertEqual((p.bumps, p.x, p.ground.id), ([("a", 0, 1)], 800, "a"))

    def test_yarn(self):
        p, _ = self.on("mino")
        p.start("yarn", 8, "fish")
        run(p, 3)
        x0, y0, x1, y1 = p.string()
        self.assertGreater(y1, y0 + 40)
        self.assertGreater(y1, 400)

    def test_nothing_of_this_on_the_desktop(self):
        p, w = self.on("minotaur")
        p.world.above = False
        run(p, 3)
        self.assertEqual(p._window_options(), {})


class Play(unittest.TestCase):
    def test_click(self):
        p = pet()
        p.start("idle", 5)
        click(p)
        self.assertEqual(p.act, "happy")
        self.assertIn("heart", [f[0] for f in p.fx])

    def test_too_many_clicks(self):
        p = pet()
        p.start("idle", 5)
        for _ in range(6):
            click(p)
            p.update(0.1)
        self.assertEqual(p.act, "dizzy")

    def test_click_elsewhere_is_not_ours(self):
        p = pet()
        self.assertFalse(p.press(p.x + 300, p.y - 40))

    def test_stroking(self):
        p = pet()
        p.start("idle", 5)
        for i in range(40):
            p.hover(p.x + (i % 8 - 4) * 6 * (1 if i // 8 % 2 else -1), p.y - 40)
            p.update(0.03)
        self.assertEqual(p.act, "love")

    def test_throw(self):
        p = pet()
        p.x = 400
        p.press(p.x, p.y - 40)
        for i in range(8):
            p.update(0.016)
            p.drag(400 + i * 25, p.world.h - 100 - i * 25)
        self.assertEqual(p.act, "held")
        x = p.x
        p.release(p.x, p.y)
        run(p, 1)
        self.assertTrue(x + 40 < p.x < x + 420, p.x - x)     # carried, not launched

    def test_solid(self):
        """A hard fling upwards does not send it flying either."""
        p = pet()
        p.press(p.x, p.y - 40)
        y = 700
        for i in range(8):
            p.update(0.016)
            p.drag(p.x, y - i * 60)
        p.release(p.x, y)
        top = p.y
        low = [top]
        run(p, 2, each=lambda p: low.__setitem__(0, min(low[0], p.y)))
        self.assertLess(top - low[0], 130)

    def test_feed(self):
        p = pet()
        p.feed()
        self.assertTrue(run(p, 10, until=lambda p: p.act == "eat"))
        self.assertEqual(p.snacks, [])

    def test_ball(self):
        p = pet()
        p.toggle_ball()
        kicked = [False]
        run(p, 15, each=lambda p: kicked.__setitem__(0, kicked[0] or p.act == "fetch" and p.ball.vy < -400))
        self.assertTrue(kicked[0])
        p.toggle_ball()
        self.assertIsNone(p.ball)

    def test_tag(self):
        p = pet()
        p.cursor(200, 1000)
        p.start_tag()
        self.assertTrue(run(p, 20, until=lambda p: p.game is None))
        self.assertTrue(p.say)
        p = pet()
        p.cursor(200, 100)          # out of reach for a good while
        p.start_tag()
        self.assertFalse(run(p, 6, until=lambda p: p.game is None))

    WINS = [Win("a", 300, 400, 700, 500), Win("b", 800, 250, 900, 600)]

    def test_hide_and_seek(self):
        """It walks to its hiding place, is found once, and that is the game."""
        places = set()
        for seed in range(24):
            p = pet(seed=seed, windows=self.WINS if seed % 3 else [])
            p.start_hide()
            last = [p.x, p.y]

            def no_jump(p):
                if p.act != "tucked":
                    d = abs(p.x - last[0]) + abs(p.y - last[1])
                    self.assertLess(d, 130, (p.act, seed))
                last[:] = p.x, p.y
            self.assertTrue(run(p, 60, until=lambda p: p.act == "tucked", each=no_jump), seed)
            places.add(p._lurk["win"])
            self.assertTrue(run(p, 20, until=lambda p: p._lurk["phase"] == "still" and p._lurk["out"] == 0.3), seed)
            c = p.clip()
            spots = [(x, y) for x in range(0, 1920, 6) for y in range(0, 1080, 6) if p.hits(x, y)]
            self.assertTrue(spots, (seed, p._lurk, c))       # it can be found
            self.assertTrue(p.press(*spots[len(spots) // 2]))
            p.release(0, 0)
            self.assertTrue(p.records["hide_time"] > 0)
            self.assertTrue(run(p, 20, until=lambda p: p.game is None), seed)
            self.assertTrue(0 <= p.x <= 1920 and p.y <= 1081)
        self.assertGreaterEqual(len(places), 5, places)

    def test_the_whole_box_counts(self):
        p = pet()
        p.start_hide()
        p._hide_run(p.x + 100, "box")
        self.assertTrue(run(p, 10, until=lambda p: p.act == "tucked"))
        x, y = p.hide["box"]
        self.assertTrue(p.press(x + 20, y - 4))
        self.assertEqual(p.hide["end"], "found")

    def test_hidden_too_well(self):
        p = pet(windows=self.WINS)
        p.start_hide()
        said = []
        self.assertTrue(run(p, 180, until=lambda p: p.game is None, each=lambda p: said.extend(p.say)))
        self.assertIn("pet_say_unfound", [k for k, _ in said])
        self.assertNotIn("hide_time", p.records)

    def test_hiding_place_goes_away(self):
        for seed in range(12):
            p = pet(seed=seed, windows=self.WINS)
            p.start_hide()
            run(p, 60, until=lambda p: p.act == "tucked")
            p.world.windows = []
            self.assertTrue(run(p, 40, until=lambda p: p.act == "tucked" and p._lurk["phase"] == "still"), seed)


class HobbyTime(unittest.TestCase):
    def test_all_of_them_come_round(self):
        """Nobody plays with it, and music plays all the time."""
        for character in settings.PET_CHARACTERS:
            p = pet(character, music=True)
            time, seen = {}, []

            def note(p):
                time[p.act] = time.get(p.act, 0) + p.delay_ms() / 1000
                if p.act in SCENES and p.t < 0.1 and (not seen or seen[-1] != p.act):
                    seen.append(p.act)
                if int(p.clock) % 60 == 0:
                    p.cursor(1500, 100)
                for name, *_ in p.scene():
                    self.assertIn(name, MANIFEST["props"])
            run(p, 4000, each=note)
            own = OWN.get(character, HOBBIES)
            self.assertEqual(set(own), set(seen), character)
            total = sum(time.values())
            self.assertLess(time.get("dance", 0) / total, 0.15, character)
            self.assertLess(time.get("sleep", 0) / total, 0.12, character)
            busy = sum(time.get(h, 0) for h in own) / total
            self.assertTrue(0.1 < busy < 0.4, (character, busy))      # and quiet in between
            self.assertGreater((time.get("idle", 0) + time.get("sit", 0)) / total, 0.2, character)

    def test_asked_to_do_something(self):
        """Always something else, never for just a moment."""
        p, shown = pet(), []
        for _ in range(len(HOBBIES)):
            p.start("idle", 5)
            p.x = 900
            p.do_something()
            shown.append(p.act)
            began = p.clock
            self.assertTrue(run(p, 40, until=lambda p: p.act not in HOBBIES and p.act not in ("show", "watch", "air", "land")))
            self.assertGreater(p.clock - began, 2, shown[-1])
        self.assertEqual(sorted(shown), sorted(HOBBIES))

    def test_unpacks_while_pacman_works(self):
        p = pet()
        p.updating = True
        self.assertTrue(run(p, 40, until=lambda p: p.act == "install"))
        run(p, 60)
        self.assertEqual(p.act, "install")
        p.updating = False
        self.assertTrue(run(p, 5, until=lambda p: p.act != "install"))

    def test_battery(self):
        from mazewallpaper.pet.app import battery_low
        with tempfile.TemporaryDirectory() as d:
            self.assertFalse(battery_low(Path(d)))
            bat = Path(d) / "BAT0"
            bat.mkdir()
            for status, capacity, low in (("Discharging", 9, True), ("Charging", 9, False), ("Discharging", 60, False), ("Discharging", "?", False)):
                (bat / "status").write_text(status + "\n")
                (bat / "capacity").write_text(f"{capacity}\n")
                self.assertEqual(battery_low(Path(d)), low)
        p = pet()
        p.low_battery = True
        self.assertTrue(run(p, 90, until=lambda p: p.act == "tired"))


class Cloaks(unittest.TestCase):
    """Shade and Echo."""
    WINS = [Win("a", 300, 400, 700, 500), Win("b", 800, 250, 900, 600)]

    def test_shade_is_elsewhere_after_a_click(self):
        dock = Win("p", 0, 1036, 1920, 44, dock=True)
        for seed in range(20):
            above = seed % 2 == 0
            p = pet("shade", seed=seed, windows=[*self.WINS, dock] if seed % 3 else [], above=above)
            p.start("idle", 5)
            x, y = p.x, p.y
            click(p)
            self.assertEqual((p.act, p.anim), ("vanish", "glitch"))
            click(p)                                     # too late, it is on its way
            self.assertTrue(run(p, 1, until=lambda p: p.act == "appear"), seed)
            self.assertGreater(abs(p.x - x) + abs(p.y - y), 500, seed)
            self.assertTrue(0 <= p.x <= 1920 and p.y <= 1080)
            spot = p.x, p.y
            self.assertTrue(run(p, 1, until=lambda p: p.act == "idle"), seed)
            self.assertEqual((p.x, p.y), spot, seed)     # really stands there

    def test_shade_leaves_shadows_and_no_dust(self):
        p = pet("shade")
        kinds = []
        p.fx.clear()
        p._walk_to(p.x + 400)
        run(p, 3, each=lambda p: (kinds.extend(k for k, *_ in p.fx), p.fx.clear()))
        p.ground, p.y, p.vy = None, 500, 0
        p.start("air", anim="fall")
        run(p, 1, each=lambda p: (kinds.extend(k for k, *_ in p.fx), p.fx.clear()))
        self.assertIn("shadow", kinds)
        self.assertNotIn("dust", kinds)

    def test_guises(self):
        for name, sign, guise in (("shade", "private", "veiled"), ("echo", "thinking", "lit")):
            p = pet(name)
            p.start("idle", 5)
            self.assertEqual((p.guise, p.opacity), ("", 1.0))
            setattr(p.world, sign, True)
            self.assertEqual(p.guise, guise)
            self.assertIn(f"{name}_{guise}", MANIFEST["guises"])
            self.assertEqual(p.opacity, 0.5 if name == "shade" else 1.0)
            p.character = "mino"
            self.assertEqual((p.guise, p.opacity), ("", 1.0))

    def test_shade_fades_and_comes_back(self):
        p = pet("shade")
        p.start("fade", 5, "idle")
        least = [1.0]
        run(p, 5.2, each=lambda p: least.__setitem__(0, min(least[0], p.opacity)))
        self.assertEqual((least[0], p.opacity), (0.15, 1.0))

    def test_their_own_ways(self):
        for name, own in (("shade", {"fade"}), ("echo", {"sentry", "scout"})):
            p, seen = pet(name, windows=self.WINS, above=True), set()
            run(p, 900, each=lambda p: seen.add(p.act))
            self.assertLessEqual(own, seen, name)

    def test_echo_never_dozes_off_by_itself(self):
        for above in (False, True):
            p, seen = pet("echo", windows=self.WINS, above=above), set()
            run(p, 2500, each=lambda p: seen.add(p.act))      # the user is long gone
            self.assertNotIn("sleep", seen)
        p.nap()
        self.assertEqual(p.act, "sleep")

    def test_echo_follows_the_cursor(self):
        p = pet("echo")
        p.start("sentry", 20)
        for x, facing in ((p.x - 400, -1), (p.x + 400, 1)):
            p.cursor(x, 100)
            p.update(0.05)
            self.assertEqual((p.facing, p.frame(MANIFEST["animations"])), (facing, 1))

    def test_echo_answers_a_click_differently_each_time(self):
        p, last = pet("echo"), None
        for _ in range(12):
            p.start("idle", 9)
            click(p)
            self.assertIn(p.act, ("tilt", "puff", "runes"))
            self.assertNotEqual(p.act, last)
            last = p.act
            run(p, 14)                                   # its patience comes back

    def test_echo_takes_cover(self):
        p = pet("echo")
        p.start("idle", 9)
        p.alert()
        self.assertEqual((p.act, p.guise), ("guard", "lit"))
        self.assertIn("pet_say_guard", [k for k, _ in p.say])
        self.assertTrue(run(p, 8, until=lambda p: p.act != "guard"))
        # Mid-air there is no taking cover; it does so once it can.
        p.ground, p.y = None, 500
        p.start("air", anim="fall")
        p.alert()
        self.assertEqual(p.act, "air")
        self.assertTrue(run(p, 20, until=lambda p: p.act == "guard"))
        p = pet("mino")
        p.start("idle", 9)
        p.alert()
        self.assertEqual(p.act, "idle")


class Temper(unittest.TestCase):
    """The Minotaur, Shade and Echo."""
    WINS = Cloaks.WINS

    def test_never_silly(self):
        """No dancing, ball, hearts or games, whatever is asked of them."""
        for name in OWN:
            p, seen, kinds = pet(name, windows=self.WINS, above=True, music=True), set(), set()
            p.dance()
            p.toggle_ball()
            self.assertIsNone(p.ball)

            def note(p):
                seen.add(p.act)
                kinds.update(k for k, *_ in p.fx)
                p.fx.clear()
                if int(p.clock) % 50 == 0:
                    p.cursor(p.rng.uniform(0, 1920), 500)
            run(p, 2500, each=note)
            self.assertFalse(seen & {"dance", "fetch", "spin", "dizzy", "dangle", "knock", "love", "tag", *HOBBIES}, name)
            self.assertFalse(kinds & {"heart", "note", "star"}, name)
            self.assertFalse(seen & {"glare", "wrath", "loom", "shun", "storm"}, name)      # not without a reason
            self.assertLessEqual({"scout", *OWN[name]}, seen, name)
            self.assertNotIn("anger", kinds, name)

    def test_patience_runs_out(self):
        for name, ends in (("minotaur", ["storm", "wrath"]), ("shade", ["loom"]), ("echo", ["wrath", "shun"])):
            p, seen = pet(name), []
            p.cursor(p.x + 500, 900)
            p.start("idle", 9)
            click(p)
            self.assertNotEqual(p.act, "glare")          # one is all right

            def note(p):
                if not seen or seen[-1] != p.act:
                    seen.append(p.act)
            for _ in range(9):
                p.press(p.x, p.y - 40)
                p.release(p.x, p.y - 40)
                run(p, 0.5, each=note)
            run(p, 9, each=note)
            for act in ["glare", *ends]:
                self.assertIn(act, seen, name)
            self.assertIn(f"{name}_angry", MANIFEST["guises"])
            self.assertEqual(p.guise, "angry", name)
            run(p, 60)
            self.assertEqual((p.anger, p.guise), (0.0, ""), name)

    def test_shade_comes_to_the_cursor(self):
        p = pet("shade")
        p.cursor(1500, 1000)
        p.x = 200
        p.provoke(3)
        self.assertTrue(run(p, 2, until=lambda p: p.act == "loom"))
        self.assertLess(abs(p.x - 1500), 100)
        self.assertEqual(p.facing, 1 if p.x < 1500 else -1)

    def test_thrown_it_answers_once_it_stands(self):
        for name in OWN:
            p = pet(name)
            p.provoke(1.0)
            p.ground, p.y = None, 400
            p.start("air", anim="fall")
            p.provoke(1.0)
            self.assertEqual(p.act, "air")
            self.assertTrue(run(p, 3, until=lambda p: p.act == "glare"), name)

    def test_food_settles_it(self):
        p = pet("minotaur")
        p.provoke(1.5)
        run(p, 3)
        p.feed()
        self.assertTrue(run(p, 40, until=lambda p: p.act == "happy"))
        self.assertEqual((p.anger, p.guise), (0.0, ""))

    def test_stroking_is_put_up_with_briefly(self):
        for name, first, last in (("minotaur", "love", "glare"), ("echo", "love", "glare"), ("shade", "vanish", "")):
            p, seen = pet(name), []
            p.start("idle", 30)
            x, y = p.x, p.y - 40
            for i in range(90):
                p.hover(x + (24 if i % 2 else -24), y)
                p.update(0.05)
                seen.append(p.act)
                if p.act in (last, "vanish"):
                    break
            self.assertEqual(next(a for a in seen if a != "idle"), first, name)
            self.assertEqual(seen[-1], last or first, name)

    def test_the_playful_ones_have_no_temper(self):
        p = pet("mino")
        self.assertFalse(p.provoke(9))
        self.assertEqual((p.anger, p.guise), (0.0, ""))


class Trial(unittest.TestCase):
    """The serious ones and the user."""
    WINS = Cloaks.WINS

    def begin(self, name, **world):
        p = pet(name, **world)
        p.x, p.y, p.ground = 900, 1080, Seg(0, 1920, 1080)
        p.start("idle", 9)
        p.cursor(1300, 1040)
        p.start_trial()
        self.assertEqual(p.game, "trial")
        return p

    def test_only_theirs(self):
        p = pet("mino")
        p.start_trial()
        p.vigil()
        self.assertIsNone(p.game)
        self.assertNotEqual(p.act, "vigil")

    def test_duel_won_by_getting_out_of_the_way(self):
        p = self.begin("minotaur")

        def dodge(p):
            close = p.act == "rush" and abs(p.x - 1300) < 200
            p.cursor(1300 if p.x < 1100 else 700, 700 if close else 1040)
        self.assertTrue(run(p, 90, until=lambda p: p.game is None, each=dodge))
        self.assertEqual((p.records["trial_minotaur"], p.act), (8, "happy"))
        self.assertEqual(p.say[-1][0], "pet_say_trial_minotaur_won")

    def test_duel_lost_by_standing_there(self):
        p = self.begin("minotaur")
        self.assertTrue(run(p, 20, until=lambda p: p.game is None, each=lambda p: p.cursor(1300, 1040)))
        self.assertEqual((p.act, p.records), ("wrath", {}))

    def test_duel_waits_for_you_but_not_forever(self):
        p, seen = self.begin("minotaur"), set()
        p.cursor(1300, 200)
        self.assertTrue(run(p, 40, until=lambda p: p.game is None, each=lambda p: seen.add(p.act)))
        self.assertNotIn("rush", seen)
        self.assertEqual(p.say[-1][0], "pet_say_trial_left")

    def test_hunt(self):
        for quick in (True, False):
            for above in (True, False):
                p = self.begin("shade", windows=self.WINS, above=above)

                def hit(p):
                    if quick and p.act == "bait" and p.t > 0.4:
                        click(p)
                self.assertTrue(run(p, 60, until=lambda p: p.game is None, each=hit))
                self.assertEqual(p.trial["won"], 10 if quick else 0)
                self.assertEqual(p.say[-1][0], "pet_say_trial_shade_" + ("won" if quick else "lost"))

    def play_stones(self, p, wrong_at=None):
        def answer(p):
            tr = p.trial
            if p.act == "rite" and tr["phase"] == "answer" and tr["left"] > 0.2:
                i = tr["order"][tr["step"]]
                if len(tr["order"]) == wrong_at:
                    i = (i + 1) % 3
                x, y, w, h = p.stone_boxes()[i]
                p.press(x + w / 2, y + h / 2)
                p.release(x + w / 2, y + h / 2)
        return run(p, 200, until=lambda p: p.game is None, each=answer)

    def test_stones(self):
        p = self.begin("echo")
        self.assertTrue(self.play_stones(p))
        self.assertEqual((p.records["trial_echo"], p.say[-1][0]), (9, "pet_say_trial_echo_won"))
        p = self.begin("echo")
        self.assertTrue(self.play_stones(p, wrong_at=4))
        self.assertEqual((p.records["trial_echo"], p.say[-1][0]), (3, "pet_say_trial_echo_best"))
        p = self.begin("echo")
        self.assertTrue(run(p, 30, until=lambda p: p.game is None))
        self.assertEqual(p.say[-1][0], "pet_say_trial_left")
        self.assertEqual(p.stone_boxes(), [])

    def test_stones_can_be_reached_anywhere(self):
        for x, y in ((36, 1080), (1884, 1080), (600, 90)):
            p = pet("echo")
            p.x, p.y, p.game, p.act = x, y, "trial", "rite"
            for bx, by, w, h in p.stone_boxes():
                self.assertTrue(0 <= bx and bx + w <= 1920 and 0 <= by, (x, y))

    def test_every_text_of_the_trials_exists(self):
        for name in OWN:
            for end in ("", "_won", "_best", "_lost"):
                for lang in STRINGS.values():
                    self.assertIn(f"pet_say_trial_{name}{end}", lang)
                    self.assertIn(f"pet_menu_trial_{name}", lang)

    def test_vigil_stays_put(self):
        for name in OWN:
            p = pet(name)
            p.start("idle", 5)
            p.vigil()
            x = p.x
            run(p, 150, each=lambda p: p.cursor(p.rng.uniform(0, 1900), 900))
            self.assertEqual((p.act, p.x), ("vigil", x), name)
            self.assertTrue(run(p, 40, until=lambda p: p.act != "vigil"), name)

    def test_shade_freezes_when_looked_at(self):
        p = pet("shade")
        p.x = 600
        p.cursor(1000, 900)
        p._do_cursor("stalk")
        run(p, 0.5)
        self.assertEqual((p.x, p.opacity), (600, 0.35))
        run(p, 2)
        x = p.x
        self.assertGreater(x, 640)
        p.cursor(1001, 900)
        run(p, 0.5)
        self.assertLess(p.x - x, 6)
        self.assertTrue(run(p, 14, until=lambda p: p.act == "vanish"))

    def test_the_cursor_gets_noticed(self):
        for name, acts in (("minotaur", {"dare"}), ("shade", {"stalk"}), ("echo", {"tilt", "runes"})):
            p, seen = pet(name), set()

            def near(p):
                seen.add(p.act)
                if int(p.clock) % 9 == 0:
                    p.cursor(min(max(p.x + 250, 0), 1919), 900)
            run(p, 500, each=near)
            self.assertLessEqual(acts, seen, name)

    def test_echo_and_the_minotaur_check_what_pacman_brings(self):
        for name, act in (("minotaur", "filter"), ("echo", "scan")):
            p, times = pet(name), [0]
            p.x = 900
            p.updating = True
            self.assertTrue(run(p, 60, until=lambda p: p.act == act), name)

    def test_scenes_end_where_they_should(self):
        """The portal, too, leaves it standing on its ground."""
        for name, scenes in OWN.items():
            for scene in scenes:
                p = pet(name, windows=self.WINS)
                p.x = 900
                p.start("idle", 5)
                p.begin(scene)
                least = [1.0]
                self.assertTrue(run(p, 30, until=lambda p: p.act != scene, each=lambda p: least.append(p.opacity)))
                self.assertEqual((p.act, p.opacity), ("idle", 1.0), scene)
                self.assertTrue(0 < p.x < 1920)
                if scene == "portal":
                    self.assertEqual(min(least), 0.0)
                    self.assertGreater(abs(p.x - 900), 200)


class Signals(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.proc = self.dir / "proc"
        self.proc.mkdir()

    def program(self, pid: int, name: str, ticks: int = 0) -> None:
        d = self.proc / str(pid)
        d.mkdir(exist_ok=True)
        (d / "comm").write_text(name + "\n")
        (d / "stat").write_text(f"{pid} ({name} x) S " + "0 " * 10 + f"{ticks} 0 0 0\n")

    def test_entropy_shield(self):
        f = self.dir / "entropy-shield" / "state.json"
        f.parent.mkdir()
        p = Privacy(self.dir, self.proc)
        p.ghost = False
        self.assertFalse(p.on())
        me = os.getpid()
        for state, where, pid, on in (
                ("connected", "Tor · DNSCrypt", me, True), ("connected", "I2P", me, True), ("connected", "DNSCrypt", me, False),
                ("connected", "Toronto, Canada", me, False), ("connecting", "Tor", me, False), ("disconnected", "", me, False),
                ("connected", "Tor", 2 ** 22 + 5, False), ("connected", "Tor", "?", False)):
            f.write_text(json.dumps({"pid": pid, "state": state, "where": where}))
            self.assertEqual(p.on(), on, (state, where, pid))
        f.write_text("[]")
        self.assertFalse(p.on())
        p.ghost = True
        self.assertTrue(p.on())

    def test_only_a_tor_of_ones_own(self):
        self.program(10, "torsocks")
        p = Privacy(self.dir, self.proc)
        p.ghost = False
        self.assertFalse(p.on())
        self.program(11, "tor")
        p = Privacy(self.dir, self.proc)
        p.ghost = False
        self.assertTrue(p.on())
        with unittest.mock.patch("os.getuid", return_value=os.getuid() + 1):     # the system's
            self.assertFalse(p.on())

    def test_effort(self):
        hz = os.sysconf("SC_CLK_TCK")

        def cpu(busy, idle):
            (self.proc / "stat").write_text(f"cpu  {busy} 0 0 {idle} 0 0 0 0 0 0\ncpu0 1 1\n")
        with unittest.mock.patch("time.monotonic") as clock:
            clock.return_value = 100.0
            self.program(5, "llama-server", 1000)
            cpu(0, 0)
            e = Effort(self.proc)
            self.assertFalse(e.on())                                    # nothing to compare with yet
            for at, ticks, busy, idle, on in ((102, 1000, 100, 900, False), (104, 1000 + hz, 200, 1800, True),
                                              (106, 1000 + hz, 1100, 1900, True), (108, 1000 + hz, 1200, 2800, False)):
                clock.return_value = float(at)
                self.program(5, "llama-server", ticks)
                cpu(busy, idle)
                self.assertEqual(e.on(), on, at)

    def test_guard_alerts(self):
        f = self.dir / "incidents.log"

        def add(level):
            with open(f, "a") as h:
                h.write(json.dumps({"level": level, "ip": "10.0.0.1"}) + "\n")
        add("dangerous")
        with unittest.mock.patch("time.monotonic") as clock:
            clock.return_value = 100.0
            g = GuardAlerts(f)
            self.assertFalse(g.new())           # from before the pet came out
            self.assertFalse(g.new())
            for level, news in (("dangerous", True), ("safe", False), ("suspicious", True)):
                add(level)
                self.assertEqual(g.new(), news, level)
            with open(f, "a") as h:
                h.write("not json\n[]\n")
            self.assertFalse(g.new())
            f.write_text("")                    # a new file is begun
            self.assertFalse(g.new())
            add("dangerous")
            clock.return_value = 500.0          # nobody has looked for a while
            self.assertFalse(g.new())
            f.unlink()
            self.assertFalse(g.new())


class PetSettings(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.old = paths.SETTINGS_FILE
        paths.SETTINGS_FILE = Path(self.dir.name) / "settings.json"

    def tearDown(self):
        paths.SETTINGS_FILE = self.old
        self.dir.cleanup()

    def test_off_until_asked_for(self):
        self.assertFalse(settings.load().pet.enabled)
        self.assertEqual(settings.load().pet.size, min(settings.PET_SIZES))

    def test_round_trip_keeps_the_rest(self):
        s = settings.Settings(current_id="x", language="tr")
        s.behaviour.FillMode = 1
        settings.save(s)
        settings.update_pet(enabled=True, character="mino", above=True)
        s = settings.load()
        self.assertEqual((s.current_id, s.language, s.behaviour.FillMode), ("x", "tr", 1))
        self.assertEqual((s.pet.enabled, s.pet.character, s.pet.above), (True, "mino", True))

    def test_a_pet_that_is_gone_gives_way_to_the_penguin(self):
        paths.SETTINGS_FILE.write_text(json.dumps({"pet": {"enabled": True, "character": "labi", "size": 3}}))
        p = settings.load().pet
        self.assertEqual((p.enabled, p.character, p.size), (True, "penguin", 3))

    def test_damaged_values(self):
        paths.SETTINGS_FILE.write_text(json.dumps(
            {"pet": {"enabled": "yes", "character": "dragon", "size": 900, "activity": True}}))
        self.assertEqual(settings.load().pet, settings.PetSettings())


class Data(unittest.TestCase):
    def test_everyone_gets_food_of_its_own(self):
        for name in settings.PET_CHARACTERS:
            p = pet(name)
            p.feed()
            kind = p.snacks[0].kind
            self.assertEqual(kind == "berry", name.startswith("mino"))
            self.assertTrue(run(p, 20, until=lambda p: p.act == "eat"))
            self.assertEqual(p.meal, kind)
            for k in FOOD.get(name, ("berry",)):
                self.assertLessEqual({k, k + "2"}, set(MANIFEST["props"]))

    def test_a_click_wakes_it(self):
        for act in ("sleep", "tired"):
            p = pet()
            p.start(act, 9)
            p.poke()
            self.assertEqual(p.act, "surprise")

    def test_none_towers_over_the_others(self):
        w, h = (n * MANIFEST["dense"] for n in MANIFEST["cell"])
        size = {}
        for name in settings.PET_CHARACTERS:
            sheet = QImage(str(DATA / f"{name}.png"))
            rows = [y for y in range(h) if any(sheet.pixelColor(x, y).alpha() for x in range(w))]
            size[name] = rows[-1] - rows[0] + 1
        self.assertLessEqual(max(size.values()), 1.4 * min(size.values()), size)

    def test_the_same_pets_everywhere(self):
        self.assertEqual(sorted(MANIFEST["pets"]), sorted(settings.PET_CHARACTERS))
        for name in settings.PET_CHARACTERS:
            self.assertTrue((DATA / f"{name}.png").is_file())
            for guise in MANIFEST["guises"]:
                self.assertTrue((DATA / f"{guise}.png").is_file())
            for lang in STRINGS.values():
                for key in (f"pet_{name}", f"pet_{name}_desc", f"pet_{name}_story"):
                    self.assertIn(key, lang)

    def test_texts_named_in_qml_exist(self):
        for f in (ROOT / "mazewallpaper" / "pet").glob("*.qml"):
            for key in re.findall(r'tr\("(\w+)"\)', f.read_text()):
                self.assertIn(key, STRINGS["en"], f.name)


if __name__ == "__main__":
    unittest.main()
