"""The three grave ones: the Minotaur, Shade and Echo. They do not play, dance
or make friends with a click. Each has work of its own, and patience that runs
out: first a look, then an outburst, and then it stays cross for a while.

A part of brain.Pet. What only Shade and Echo do is in cloaked.py.
"""
from __future__ import annotations

import math

# Their scenes, as in hobbies.HOBBIES: (seconds, animation, needs the floor, room in
# front). All of it can be done on top of a window as well, where there is room.
OWN = {
    "minotaur": {"axe": ((9, 18), "hold", False, 0), "post": ((10, 20), "idle", False, 0),
                 "wall": ((11, 11), "build", False, 58), "gate": ((8, 8), "build", False, 46),
                 "forge": ((9, 15), "build", False, 38), "lift": ((10.4, 10.4), "idle", False, 0),
                 "filter": ((12, 12), "idle", False, 72), "torch": ((10, 18), "build", False, 28)},
    "shade": {"relays": ((10, 10), "idle", False, 54), "cipher": ((8, 15), "hold", False, 0),
              "wipe": ((8.5, 8.5), "build", False, 66), "camera": ((8.5, 8.5), "idle", False, 52),
              "shred": ((8.4, 8.4), "build", False, 38), "portal": ((5, 5), "idle", False, 96),
              "note": ((7.5, 7.5), "hold", False, 0), "decoys": ((6, 9), "idle", False, 0)},
    "echo": {"tome": ((10, 20), "hold", False, 0), "ward": ((7, 13), "idle", False, 0),
             "seal": ((8, 8), "build", False, 42), "mind": ((8, 14), "idle", False, 0),
             "scan": ((10, 10), "build", False, 56), "backup": ((9.5, 9.5), "build", False, 54),
             "scribe": ((10, 10), "hold", False, 0), "glass": ((14, 24), "sit", False, 34)},
}
SMOOTH = ("ward", "relays", "wall", "filter", "camera", "portal", "decoys", "scan", "backup")     # need every frame
AT_UPDATES = {"minotaur": "filter", "echo": "scan"}      # what they do when pacman gets to work
MUTE = ("heart", "note", "star")     # not their style
RAGE = ("glare", "wrath", "storm", "loom", "shun")
GLARE, BURST = 1.4, 3.0                 # how much bother it takes
CROSS = 1.0                             # above this it is in a bad mood
COOLING = 0.07                          # and this much of it passes in a second


class Stern:
    def _init_stern(self) -> None:
        self.anger = 0.0
        self._owed = False              # was wronged in mid-air: it answers once it stands
        self._petted = 0.0              # when somebody began to stroke it
        self._looming = False
        self._saw_update = False

    @property
    def stern(self) -> bool:
        return self.character in OWN

    @property
    def cross(self) -> bool:
        return self.stern and (self.anger >= CROSS or self.act in RAGE)

    # ── by themselves ─────────────────────────────────────────────────────

    def _stern_options(self, ways: list, asleep: float) -> dict[str, float]:
        """All they may do of what the others do, and rounds of their own."""
        return {"hobby": 6.0 if self.clock >= self._hobby_at else 0.0, "rest": 3.2, "idle": 1.2, "walk": 1.4,
                "prowl": 2.6, "scout": 1.4, "sleep": asleep, "travel": 4.0 if ways else 0.0, **self._cursor_options()}

    def _prowl(self) -> None:
        """A slow round to the far end of its ground, and a look about."""
        a, b = max(self.open_floor() or [(self.x, self.x)], key=lambda r: r[1] - r[0])
        self._walk_to(a if self.x - a > b - self.x else b)
        self.speed, self.dur, self.then = 15 * self.scale, 14.0, "survey"

    def _brood(self) -> None:
        """What it does while it is cross."""
        if self.rng.random() < 0.45:
            self._glare()
        else:
            self._prowl()

    # ── patience ──────────────────────────────────────────────────────────

    def _cool(self, dt: float) -> None:
        self.anger = max(0.0, self.anger - COOLING * dt)

    def provoke(self, much: float) -> bool:
        """Something it does not care for. True if it has had enough."""
        if not self.stern or self.game:
            return False
        self.anger = min(4.0, self.anger + much)
        if self.anger < GLARE:
            return False
        if self.act in ("air", "held", "climb", "lurk", "tucked") or self.ground is None:
            self._owed = True
        elif self.anger >= BURST:
            self._burst()
        else:
            self._glare()
        return True

    def _settle(self) -> bool:
        """Back on its feet: now for whoever threw it."""
        if not self._owed:
            return False
        self._owed = False
        self._burst() if self.anger >= BURST else self._glare()
        return True

    def _face_cursor(self) -> None:
        cur = self.world.cursor
        if cur and self._on_screen(cur) and abs(cur[0] - self.x) > self.half * 0.5:
            self.facing = 1 if cur[0] > self.x else -1

    def _glare(self) -> None:
        self._face_cursor()
        self._emit("anger", 11, 2)
        self.start("glare", 1.8, then="survey")

    def _burst(self) -> None:
        self.anger = 2.2                # stays cross for a while
        self._face_cursor()
        cur = self.world.cursor
        here = cur is not None and self._on_screen(cur)
        if self.character == "shade":
            self._looming = here
            self._emit("anger", 11, 2)
            self.start("vanish", 0.225, "glitch")
        elif self.character == "minotaur" and here and abs(cur[0] - self.x) > 2 * self.half:
            self._emit("anger", 11, 2)
            self.start("storm", 1.6, "charge", then="wrath")
        else:
            self._wrath()

    def _wrath(self) -> None:
        self.start("wrath", 1.6, then="shun" if self.character == "echo" else "survey")
        self._emit("anger", 11, 2)
        if self.character == "echo":
            for i, dx in enumerate((-15, -8, 0, 8, 15)):
                self._emit(f"ember{i % 3}", dx, 5 - 5 * (i % 2))
        else:
            self._dust()
            win = self._on_window()
            if win:
                self._bump(win.id, 0, 1)

    def _loom(self) -> None:
        """Shade, right beside the cursor all of a sudden."""
        self._looming = False
        x = self.world.cursor[0]
        spots = [(a, b, s) for s in self.segments() for a, b in self.open_floor(s)]
        if spots:
            def off(spot):
                a, b, s = spot
                return abs(min(max(x, a), b) - x) + abs(s.y - self.world.cursor[1])
            a, b, seg = min(spots, key=off)
            side = -1 if x - a > b - x else 1
            self.x, self.y = min(max(x + side * self.half * 1.6, a), b), seg.y
            self._attach(seg)
        self._face_cursor()
        self.start("appear", 0.225, "unglitch", then="loom")

    def _stern_next(self, then: str) -> bool:
        if then == "survey":
            self._look_around(self.rng.uniform(2.5, 5))
        elif then == "study":
            self._face_cursor()
            self.start("tilt", 1.8, then="runes")
        elif then == "runes":
            self._runes()
        elif then == "bait":
            self.start("bait", max(0.7, 1.75 - 0.11 * self.trial["n"]), "idle")
        elif then == "wrath":
            self._wrath()
        elif then == "shun":            # turns its back on you
            self.start("shun", self.rng.uniform(5, 8), "back", then="survey")
        elif then == "loom":
            self._emit("anger", 11, 2)
            self.start("loom", 2.0, "glare", then="leave")
        elif then == "leave":
            self.start("vanish", 0.225, "glitch")
        else:
            return False
        return True

    # ── the mouse ─────────────────────────────────────────────────────────

    def _stern_poke(self) -> None:
        if self.act in ("vanish", "appear", "wrath", "storm", "loom", "gasp"):
            return
        if self.act == "lurk":
            self.provoke(0.8)
            return self._lurk.update(left=0, phase="in")
        if self.provoke(1.6 if self.act in ("sleep", "tired") else 0.8) or self.act == "climb":
            return
        self._face_cursor()
        if not self._answer_click():
            self._own_answer()

    def _stern_stroke(self) -> None:
        """Shade will not be touched. The others put up with it, briefly."""
        if self.character == "shade":
            self.anger = min(4.0, self.anger + 0.5)
            self._answer_click()
            return
        if self.act != "love":
            self._petted = self.clock
            self.start("love", 1.0)
        self.t = 0.0
        if self.clock - self._petted > 2.6:
            self._stroke[4] = None
            self.provoke(max(0.8, 1.6 - self.anger))

    # ── you and your cursor ───────────────────────────────────────────────

    def _cursor_options(self) -> dict[str, float]:
        """With the cursor nearby each has something to do about it."""
        cur = self.world.cursor
        if not cur or not self._on_screen(cur) or abs(cur[0] - self.x) > 560:
            return {}
        return {{"minotaur": "dare", "shade": "stalk", "echo": "study"}[self.character]: 2.4}

    def _do_cursor(self, pick: str) -> None:
        self._face_cursor()
        if pick == "dare":                  # lowers his horns and scrapes the ground
            self.start("dare", self.rng.uniform(2, 3.4), "charge", then="survey")
        elif pick == "stalk":
            self.start("stalk", 14, "idle", then="survey")
        else:
            cur = self.world.cursor
            way = -1 if cur[0] > self.x else 1
            self._walk_to(cur[0] + way * self.half * 2.4)
            self.then = "study"

    @property
    def _watched(self) -> bool:
        """The cursor has just moved: Shade does not, then."""
        return self.clock - self._cursor_moved < 0.7

    def _stalk(self, dt: float) -> None:
        cur = self.world.cursor
        if self._watched or not cur:
            return self.play("idle")
        self.play("walk")
        if self._go(cur[0] - self.facing * 20 * self.scale, 26 * self.scale, dt) and self.act == "stalk":
            self._emit("bang", 0, 2)
            self.start("idle", 1.6, then="leave")       # it was right behind you

    def vigil(self) -> None:
        """Asked to stand guard: it stays on this very spot for a few minutes."""
        if self.stern and self.game is None and self.ground is not None and self.act not in ("held", "air", "climb", "lurk"):
            self.anger = 0.0
            self.start("vigil", 180.0, "sentry" if self.character == "echo" else "idle")

    def _own_answer(self) -> None:
        """The Minotaur's to a click: a nod, a snort or a stamp, never the same twice."""
        self._answer = self.rng.choice([a for a in ("happy", "snort", "stamp") if a != self._answer])
        if self._answer == "happy":
            return self.start("happy", 1.04)
        self.start(self._answer, 0.8 if self._answer == "snort" else 0.5, "charge" if self._answer == "snort" else "land")
        if self._answer == "snort":
            for dx in (9, 14):
                self.fx.append(("dust", self.x + self.facing * dx * self.scale, self.y - 13 * self.scale))
        else:
            self._dust()
            win = self._on_window()
            if win:
                self._bump(win.id, 0, 1)

    # ── their work ────────────────────────────────────────────────────────

    def _spark(self, dx: float, up: float) -> None:
        f = self._hb.get("f", self.facing)
        self.fx.append(("spark", self.x + f * dx * self.scale, self.y - up * self.scale))

    def _once(self, key: str) -> bool:
        if self._hb.get(key):
            return False
        self._hb[key] = True
        return True

    def _own_step(self, dt: float) -> None:
        a, t, rng, S = self.act, self.t, self.rng, self.scale
        f = self._hb.get("f", self.facing)
        if a == "axe" and t % 2.4 < 1.5 and self._every(0.22):
            self._spark(13 + rng.uniform(-2, 3), 4)
        elif a == "wall":
            self.play("build" if t < 8.6 else "back" if t > 9 else "idle")
        elif a == "gate":
            self.play("show" if t < 1.5 else "build" if t < 5 else "idle")
            if t >= 4.6 and self._once("shut"):
                for dx in (20, 40):
                    self.fx.append(("dust", self.x + f * dx * S, self.y - 4))
        elif a == "forge":
            self.play("build" if t % 1.1 > 0.75 else "show")
            if t % 1.1 > 0.75 and self.dur - t > 1.5 and self._every(0.5):
                for dx in (22, 27):
                    self._spark(dx + rng.uniform(-2, 2), 13)
        elif a == "lift":
            self.play("show" if self._lifted() else "idle")
        elif a == "filter":
            i, k = self._packet()
            if i < 6 and not self._good(i) and k >= 0.72:
                self.play("wrath")
                if self._once(f"hit{i}"):
                    self._spark(17, 12)
                    self.fx.append(("dust", self.x + f * 17 * S, self.y - 9 * S))
            else:
                self.play("idle")
        elif a == "torch":
            self.play("build" if t < 2.4 else "sit")
            if 1.2 < t < 2.2 and self._every(0.25):
                self._spark(18, 24)
        elif a == "wipe":
            self.play("build" if t < 7 else "idle")
        elif a == "camera":
            self.play("glitch" if 4.2 < t < 4.45 else "idle")
            if t >= 4.4 and self._once("dead"):
                self._spark(38, 34), self._spark(44, 32)
            if t >= 5.05 and self._once("down"):
                self.fx.append(("dust", self.x + f * 40 * S, self.y - 4))
        elif a == "shred":
            self.play("build" if t < 6.2 else "idle")
        elif a == "portal":
            hb = self._hb
            if self._once("set"):
                hb["in"] = self.x + f * 22 * S
                hb["out"] = self.x + f * min(self._room(f), rng.uniform(85, 150) * S)
            if 1.2 < t < 2.2:
                self.play("walk")
                self._go(hb["in"], 28 * S, dt)
            elif t >= 2.2 and self._once("through"):
                self.x = hb["out"]
            if t >= 2.2:
                self.play("idle")
        elif a == "tome" and self._every(4.5):
            self._emit(f"rune{rng.randrange(3)}", rng.uniform(-9, 9), 3)
        elif a == "seal":
            self.play("build" if t < 5 else "idle")
            if t >= 4.4 and self._once("sealed"):
                for i, dx in enumerate((19, 26, 33)):
                    self.fx.append((f"rune{i}", self.x + f * dx * S, self.y - 22 * S))
        elif a in ("scan", "backup"):
            self.play("build" if t < 7.6 else "idle")

    def _lifted(self) -> bool:
        return 0.8 < self.t % 2.6 < 1.9

    def _packet(self) -> tuple[int, float]:
        """The filter: which packet is on its way, and how far."""
        return int(self.t / 1.9), self.t % 1.9 / 1.9

    def _good(self, i: int) -> bool:
        return (i + int(self._hb["pause"] * 7)) % 3 != 0

    def _own_opacity(self) -> float:
        """Shade is not always all there."""
        a, t = self.act, self.t
        if a == "stalk" and self._watched or a == "vigil":
            return 0.35
        if a == "camera" and 1.2 < t < 4.2:
            return 0.3
        if a == "portal":
            return 0.0 if 2.0 < t < 2.5 else 1.0
        return 1.0

    def _own_scene(self, put) -> None:
        a, t, hb = self.act, self.t, self._hb
        if a == "axe":
            put("axeh", 3 + (t % 2.4 < 1.5) * (int(t * 5) % 2), -1)
        elif a == "post" or a == "vigil" and self.character == "minotaur":
            put("axe", 17, 0)
        elif a == "wall":               # a new stretch of the labyrinth
            for i, (dx, up) in enumerate(((22, 0), (35, 0), (48, 0), (28, 9), (41, 9), (22, 18), (35, 18), (48, 18))):
                k = t - 0.5 - i
                if k > 0:
                    put("block", dx, up + max(0.0, 10 - 60 * k), front=False)
        elif a == "gate":
            put(f"gate{min(3, int(max(0.0, t - 1.6) / 1.0))}", 30, 0, front=False)
        elif a == "forge":
            put("anvil", 25, 0, front=False)
            put("hot", 25, 11)
            put("hammer1" if t % 1.1 > 0.75 else "hammer0", 18 if t % 1.1 > 0.75 else 14, 12 if t % 1.1 > 0.75 else 20, flip=self.facing < 0)
        elif a == "lift":
            put("bar", 0, 27 if self._lifted() else 0)
        elif a == "filter":             # his own firewall: what may pass, passes
            i, k = self._packet()
            if i < 6:
                if self._good(i):
                    put("packet_good", 68 - 104 * k, 6, front=False)
                elif k < 0.72:
                    put("packet_bad", 68 - 70 * k, 6)
        elif a == "torch":
            put("torch0" if t < 2.2 else f"torch{1 + int(t * 6) % 2}", 20, 0, front=False)
        elif a == "relays":             # a message on its way through Tor: three stops, and out
            leg = max(0.0, (t - 1.2) % 4.0 / 0.8)
            for i in range(3):
                put(f"relay{int(t > 1.2 and leg >= i + 0.8)}", 20 + 14 * i, 12 + 8 * (i % 2), front=False)
            if t > 1.2 and leg < 4:
                stops = ((10, 13), (20, 15), (34, 23), (48, 15), (60, 17))
                i = int(leg)
                (x0, y0), (x1, y1) = stops[i], stops[i + 1]
                k = leg - i
                put("bit", x0 + (x1 - x0) * k, y0 + (y1 - y0) * k)
        elif a == "cipher":
            put(f"cipher{int(t * 3) % 4}", 0, 36)
        elif a == "wipe":               # its own footprints, gone one after the other
            for i in range(6):
                if t < 1.4 + i:
                    put("print", 16 + 9 * i, 0, front=False)
        elif a == "camera":             # looks everywhere and does not find it; then it looks no more
            fall = max(0.0, t - 4.5)
            put("cam0" if t < 4.4 else "cam1", 40 + (3 * math.sin(t * 2) if t < 4.4 else 0), max(0.0, 26 - 95 * fall * fall),
                flip=(self.facing < 0) != (t < 4.4 and math.sin(t * 2) > 0.6))
        elif a == "shred":              # deleted, and not to be recovered
            put(f"shred{min(3, int(max(0.0, t - 1.0) / 1.5))}", 25, 0, front=False)
        elif a == "portal" and "in" in hb:
            for n, start, end in (("in", 0.3, 3.0), ("out", 1.4, 4.6)):
                if start < t < end:
                    put(f"portal{int(t * 5) % 2}", (hb[n] - self.x) * hb["f"] / self.scale, 0, front=n == "in" and t < 2.4 or n == "out" and t < 2.7)
        elif a == "note":               # read, and gone
            put("note0" if t < 3.4 else f"note{min(3, 1 + int((t - 3.4) / 0.9))}", 0, -1)
        elif a == "decoys":             # which one is it?
            d = 27 * math.sin(math.pi * min(1.0, t / self.dur)) ** 0.6
            put("shadow", d, 0, front=False, flip=self.facing < 0)
            put("shadow", -d, 0, front=False, flip=self.facing < 0)
        elif a == "tome":
            put("tome1" if 0.8 < t < self.dur - 0.9 else "tome0", 0, -1)
        elif a == "ward":
            for i in range(3):
                w = t * 1.7 + i * math.tau / 3
                put(f"rune{i}", 21 * math.cos(w), 15 + 4 * math.sin(w), front=math.sin(w) < 0)
        elif a == "seal":
            put("chest0" if t < 2 else "chest1" if t < 4.4 else "chest2", 27, 0, front=False)
        elif a == "mind":               # the local model at work
            put(f"mind{int(t * 2.2) % 4}", 0, 36)
        elif a == "scan":
            for i in range(3):
                k = (t - 0.8 - 2.2 * i) / 1.9
                bad = i == int(hb["pause"] * 5) % 5
                put("doc0" if k < 1 else "doc2" if bad else "doc1", 20 + 15 * i, 4, front=False)
                if 0 < k < 1:
                    put("beam", 20 + 15 * i, 4 + 14 * abs(1 - 2 * k))
        elif a == "backup":             # block by block, and then once more to be sure
            n = min(4, int(max(0.0, t - 0.8) / 1.6))
            put("disk4", 21, 0, front=False)
            put(f"disk{n}", 45, 0, front=False)
            k = (t - 0.8) % 1.6 / 1.6
            if t > 0.8 and n < 4:
                put("cube", 21 + 24 * k, 8 + 34 * k * (1 - k))
        elif a == "scribe":
            n = min(3, int(t / 2.7))
            put(f"scroll{n}", 0, -1)
            if t < 8.1:
                put("quill", -4 + (t % 2.7) * 3.6, 8 - 3 * n + int(t * 8) % 2)
        elif a == "glass":
            put(f"glass{min(3, int(t / self.dur * 4))}", 23, 0, front=False)
