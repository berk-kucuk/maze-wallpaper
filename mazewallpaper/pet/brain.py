"""What the pet does. Pure Python: the window feeds it the world and the mouse,
calls update(), and draws the result.

Coordinates are logical pixels of the pet's screen, y pointing down. The pet's
position is the point between its feet.
"""
from __future__ import annotations

import math
import random
from collections import deque
from dataclasses import dataclass, field

from mazewallpaper.pet.cloaked import Cloaked
from mazewallpaper.pet.hide import HideAndSeek
from mazewallpaper.pet.hobbies import BUSY, SCENES, SEAT, Hobbies
from mazewallpaper.pet.windows import LOOSE, WindowPlay
from mazewallpaper.pet.stern import MUTE, RAGE, Stern
from mazewallpaper.pet.trials import Trials

# The pet should feel solid: it falls fast, hardly bounces, and a throw carries
# it an arm's length rather than across the screen.
GRAVITY = 4400.0
FALL_MAX = 2600.0
THROW, THROW_MAX = 0.4, 950.0
CALM, NORMAL, PLAYFUL = 0, 1, 2
FOOD = {"robot": ("ram", "cell"), "penguin": ("fish",), "shade": ("cookie",), "echo": ("amber",)}   # the others like berries
SLIDE_ROOM = 34 + 92 + 20    # the run-up, the slide and some to spare
MOVING = 16      # delay_ms() while something moves; the window uses the screen's own rate
_PACE = {CALM: 2.4, NORMAL: 1.0, PLAYFUL: 0.55}

# No mouse movement for this long: probably nobody there, so nap more.
AWAY_AFTER = 600.0
TAG_LIMIT = 60.0


@dataclass(frozen=True)
class Win:
    """A window or panel on the pet's screen."""
    id: str
    x: float
    y: float
    w: float
    h: float
    dock: bool = False
    full: bool = False
    active: bool = False


@dataclass(frozen=True)
class Seg:
    """A piece of ground: a level stretch something can stand on."""
    x0: float
    x1: float
    y: float
    id: str = ""        # "" is the bottom of the screen
    dock: bool = False


@dataclass
class World:
    w: float = 1920
    h: float = 1080
    windows: list[Win] = field(default_factory=list)   # topmost first
    above: bool = False          # the pet is drawn over windows
    cursor: tuple[float, float] | None = None
    music: bool = False
    activity: int = NORMAL
    private: bool = False        # an anonymous session; see signals.py
    thinking: bool = False       # a local model or the processor is hard at work
    rect = Win                  # for windows.py, which cannot import this module


def _cut(ranges, a, b):
    out = []
    for x0, x1 in ranges:
        if b <= x0 or a >= x1:
            out.append((x0, x1))
            continue
        if a > x0:
            out.append((x0, a))
        if b < x1:
            out.append((b, x1))
    return out


@dataclass
class Thing:
    """The yarn ball or something to eat: it falls, bounces and rolls."""
    kind: str
    x: float
    y: float                     # its lowest point
    r: float
    vx: float = 0.0
    vy: float = 0.0
    held: bool = False
    turn: float = 0.0
    age: float = 0.0
    own: bool = False            # the pet brought it out itself
    resting: bool = False


@dataclass
class Critter:
    kind: str
    x: float
    y: float
    t: float = 0.0
    dir: int = 1


class Pet(WindowPlay, HideAndSeek, Hobbies, Cloaked, Stern, Trials):
    def __init__(self, character: str, scale: int, world: World, rng: random.Random | None = None):
        self.world = world
        self.rng = rng or random.Random()
        self.character = character
        self.scale = scale
        self.x = world.w * self.rng.uniform(0.3, 0.7)
        self.y = self.height
        self.vx = self.vy = 0.0
        self.facing = 1              # 1 right, -1 left
        self.clock = 0.0
        self.act = "air"
        self.t = 0.0                 # time in this act
        self.dur = 0.0
        self.anim = "fall"
        self.anim_t = 0.0
        self.ground: Seg | None = None
        self._ground_win: Win | None = None
        self.target = 0.0
        self.speed = 0.0
        self.then: str | None = None
        self._recent: deque[str] = deque(maxlen=3)
        self._danced = -999.0        # when it last danced
        self._had_music = False
        self.ball: Thing | None = None
        self.snacks: list[Thing] = []
        self.critter: Critter | None = None
        self.fx: list[tuple[str, float, float]] = []
        self.say: list[tuple[str, dict]] = []
        self.records: dict[str, float] = {}
        self.game: str | None = None     # "tag" | "hide"
        self.game_t = 0.0
        self.hide = {}
        self._blink_at = 2.0
        self._cursor_moved = 0.0
        self._cursor_off = 0.0
        self._clicks: deque[float] = deque(maxlen=12)
        self._climb: tuple[str, int] | None = None    # (window, side)
        self._press = None               # (what, x, y, clock)
        self._grab = (0.0, 0.0)
        self._trail: deque[tuple[float, float, float]] = deque(maxlen=8)
        self._stroke = [0.0, 0, 0, 0.0, None]    # distance, turns, direction, last clock, last x
        self._kicks = 0
        self._fx_at = 0.0
        self._dt = 0.0
        self._tired_at = 0.0         # when a chase stops being fun, jumps included
        self.meal = ""               # what it is eating
        self.paused = False
        self._string_end: tuple[float, float] | None = None
        self._init_windows()
        self._init_hobbies()
        self._init_cloaked()
        self._init_stern()
        self._init_trials()

    # ── sizes ─────────────────────────────────────────────────────────────

    @property
    def half(self) -> float:
        return 12.0 * self.scale

    @property
    def height(self) -> float:
        return 33.0 * self.scale

    def hits(self, x: float, y: float) -> bool:
        y += self.y - self.drawn_y if self.act in SEAT else 0.0
        b = self.box()
        if b and b[0] <= x <= b[0] + b[2] and b[1] <= y <= b[1] + b[3]:
            return True
        c = self.clip()
        if c and not (c[0] <= x <= c[0] + c[2] and c[1] <= y <= c[1] + c[3]):
            return False
        return abs(x - self.x) <= self.half * 1.1 and self.y - self.height <= y <= self.y + 2

    # ── ground ────────────────────────────────────────────────────────────

    def segments(self) -> list[Seg]:
        wd = self.world
        segs = [Seg(0, wd.w, wd.h)]
        over: list[Win] = []
        for win in wd.windows:
            usable = (win.dock and win.y > wd.h * 0.5) or (
                wd.above and not win.dock and not win.full
                and self.height * 0.8 < win.y < wd.h - self.height * 0.3)
            if usable:
                ranges = [(max(0.0, win.x), min(wd.w, win.x + win.w))]
                for o in over:
                    if o.y < win.y < o.y + o.h:
                        ranges = _cut(ranges, o.x, o.x + o.w)
                segs += [Seg(a, b, win.y, win.id, win.dock) for a, b in ranges if b - a >= self.half]
            over.append(win)
        return segs

    def open_floor(self, g: Seg | None = None) -> list[tuple[float, float]]:
        """Where on its ground, or this one, the pet can be seen. Above
        windows: everywhere."""
        g = g or self.ground or Seg(0, self.world.w, self.world.h)
        ranges = [(max(g.x0, self.half), min(g.x1, self.world.w - self.half))]
        if g.id and not g.dock:
            ranges = [(g.x0 + self.half * 0.4, g.x1 - self.half * 0.4)]
        if not self.world.above:
            for w in self.world.windows:
                if not w.dock and w.y < g.y - self.height * 0.5 and w.y + w.h > g.y - self.height * 0.5:
                    ranges = _cut(ranges, w.x - self.half, w.x + w.w + self.half)
        return [(a, b) for a, b in ranges if b > a]

    def out_of_sight(self) -> bool:
        if self.game or self.act == "held":
            return False
        if any(w.full for w in self.world.windows):
            return True
        return not self.world.above and not self.open_floor()

    # ── acts ──────────────────────────────────────────────────────────────

    def play(self, anim: str) -> None:
        if anim != self.anim:
            self.anim, self.anim_t = anim, 0.0

    def start(self, act: str, dur: float = 0.0, anim: str | None = None, then: str | None = None) -> None:
        self.act, self.t, self.dur, self.then = act, 0.0, dur, then
        self.play(anim or act)
        self.anim_t = 0.0

    def _emit(self, kind: str, dx: float = 0.0, dy: float = 0.0) -> None:
        if self.stern and kind in MUTE:
            return
        self.fx.append((kind, self.x + dx * self.scale, self.y - self.height + dy * self.scale))

    def _every(self, seconds: float) -> bool:
        if self.clock >= self._fx_at:
            self._fx_at = self.clock + seconds
            return True
        return False

    def leap(self, tx: float, ty: float) -> None:
        """Jump so as to come down on (tx, ty)."""
        tx = min(max(tx, self.half), self.world.w - self.half)
        apex = min(self.y, ty) - 9 * self.scale
        up = math.sqrt(2 * GRAVITY * max(1.0, self.y - apex))
        total = up / GRAVITY + math.sqrt(2 * max(1.0, ty - apex) / GRAVITY)
        self.vy = -up
        self.vx = (tx - self.x) / total
        if abs(tx - self.x) > 4:
            self.facing = 1 if tx > self.x else -1
        self.ground = self._ground_win = None
        self.start("air", anim="jump")

    def _walk_to(self, x: float, run: bool = False) -> None:
        self.target = x
        self.speed = (72 if run else 22) * self.scale
        self.start("walk", 12.0, "run" if run else "walk")

    def choose(self) -> None:
        """Pick something to do. Nothing here waits for the user: left alone,
        the pet keeps finding its own amusements."""
        rng, wd = self.rng, self.world
        pace = _PACE.get(wd.activity, 1.0)
        away = self.clock - self._cursor_moved > AWAY_AFTER
        if self.game == "tag":
            return self.start("tag", anim="run")
        if self.game == "hide":
            return self._hide_next()
        if self.game == "trial":
            return self._trial_next()
        if self.snacks:
            return self.start("tosnack", 20, "run")
        if self.news():
            return None
        if wd.music and not self._had_music and not self.stern:         # the music has just begun
            self._had_music = True
            return self.dance()
        self._had_music = wd.music
        if self.cross:
            return self._brood()
        if self.ball and not self.ball.held and not self.ball.resting:
            return self._fetch()
        guard = self.character == "echo"             # on duty: it only sleeps when sent to bed
        if away and guard and rng.random() < 0.6:
            return self._look_around(rng.uniform(20, 40))
        if away and not guard and rng.random() < 0.6:
            return self.start("sleep", rng.uniform(40, 90))

        floor = self.open_floor()
        ways = self._ways()
        cur = wd.cursor
        near = cur is not None and abs(cur[0] - self.x) < 520 and self._on_screen(cur)
        options = {
            "hobby": 6.0 if self.clock >= self._hobby_at else 0.0,
            "rest": 3.2,
            "idle": 1.4, "walk": 3.6, "run": 0.9, "sit": 1.0, "stretch": 0.6, "spin": 0.4, "back": 0.3,
            "hop": 0.3, "sleep": 0.0 if guard else {CALM: 0.9, NORMAL: 0.5, PLAYFUL: 0.15}.get(wd.activity, 0.5),
            "dance": 1.6 if wd.music and self.clock - self._danced > 60 else 0.0,
            "travel": 4.0 if ways else 0.0,
            "ball": 1.0 if self.ball else (0.5 if wd.activity else 0.15),
            "holo": 1.6 if self.character == "robot" else 0.0,
            "slide": 1.6 if self.character == "penguin" and self._slide_way() else 0.0,
            "curious": 1.8 if near else 0.0,
        }
        if self.stern:                       # none of that: these have their own ways
            options = self._stern_options(ways, options["sleep"])
        extra, cloaked = self._window_options(), self._cloaked_options()
        options.update(extra | cloaked)
        for name in self._recent:
            options[name] = options.get(name, 0) * 0.12
        pick = rng.choices(list(options), list(options.values()))[0]
        if pick != "hobby":                  # those take turns by themselves
            self._recent.append(pick)

        def somewhere(far: float = 0.0) -> float:
            if not floor:
                return self.x
            for _ in range(8):
                a, b = rng.choices(floor, [b - a for a, b in floor])[0]
                x = rng.uniform(a, b)
                if abs(x - self.x) >= far:
                    break
            return x

        if pick == "rest":                   # it need not be busy all the time
            return self.start(rng.choice(("idle", "idle", "sit")), rng.triangular(5, 30, 9) * pace)
        if pick == "hobby":
            name = self._next_hobby()
            if name:
                return self.begin(name)
            pick = "walk"
        if pick in extra:
            self._do_window(pick)
        elif pick in cloaked:
            self._do_cloaked(pick)
        elif pick == "walk":
            self._walk_to(self.x + max(-420, min(420, somewhere(60) - self.x)))
        elif pick == "run":
            self._walk_to(somewhere(300), run=True)
        elif pick == "curious":
            self._walk_to(cur[0] + rng.choice((-1, 1)) * self.half * 2.2)
            self.then = "look"
        elif pick == "hop":
            self.leap(self.x + self.facing * rng.uniform(0, 10) * self.scale, self.y)
        elif pick == "travel":
            way = rng.choice(ways)
            if way[0] == "leap":
                self.leap(way[1], way[2])
            elif way[0] == "down":
                self._walk_to(way[1])
            else:
                self._go_climb(way)
        elif pick == "ball":
            if not self.ball:
                self.throw_in_ball(own=True)
            self._fetch()
        elif pick == "holo":
            self.start("holo", 6.5, "show", then="cheer")
        elif pick == "slide":
            way = rng.choice(self._slide_way())
            self._walk_to(self.x + way * 34 * self.scale, run=True)
            self.then = "slide"
        elif pick in ("dare", "stalk", "study"):
            self._do_cursor(pick)
        elif pick == "prowl":
            self._prowl()
        elif pick == "scout":
            self._look_around(rng.uniform(5, 9))
        elif pick == "idle":
            self.start("idle", rng.uniform(1.2, 2.8) * pace)
        elif pick == "dance":
            self.dance()
        elif pick == "sit":
            self.start("sit", rng.uniform(2.5, 5) * pace)
        elif pick == "sleep":
            self.start("sit" if self.stern else "stretch", 0.76, then="nap")
        else:   # stretch, spin, back
            self.start(pick, {"stretch": 1.5, "spin": 0.88, "back": 1.4 * pace}[pick])

    def _slide_way(self) -> list[int]:
        """Sides with room for a run-up and a slide on its belly."""
        return [w for w in (-1, 1) if self._room(w) > SLIDE_ROOM * self.scale]

    def _fetch(self) -> None:
        self._kicks = self.rng.randint(2, 5)
        self._tired_at = self.clock + 14
        self.start("fetch", 14, "run")

    # ── things the user can ask for ───────────────────────────────────────

    def throw_in_ball(self, own: bool = False) -> None:
        r = 6.0 * self.scale
        x = min(max(self.x + self.facing * 30 * self.scale, r), self.world.w - r)
        self.ball = Thing("ball", x, self.y - self.height * (0.4 if own else 1.6), r,
                          vx=self.facing * 90.0, vy=-260.0, own=own)

    def toggle_ball(self) -> None:
        if self.stern:
            return
        if self.ball:
            self.fx.append(("dust", self.ball.x, self.ball.y - self.ball.r))
            self.ball = None
            if self.act == "fetch":
                self.start("idle", 0.6)
        else:
            self.throw_in_ball()
            if self._free():
                self._fetch()

    def feed(self) -> None:
        r = 4.0 * self.scale
        a, b = self.open_floor()[0] if self.open_floor() else (r, self.world.w - r)
        x = min(max(self.x + self.rng.choice((-1, 1)) * self.rng.uniform(50, 90) * self.scale, a), b)
        self.snacks.append(Thing(self.rng.choice(FOOD.get(self.character, ("berry",))), x, max(r, self.y - self.height * 2.2), r))
        if self._free():
            self.start("tosnack", 20, "run")

    def nap(self) -> None:
        self.start("sleep", self.rng.uniform(25, 45))

    def dance(self) -> None:
        if self.stern:
            return
        self._danced = self.clock
        self.start("dance", self.rng.uniform(6, 10))

    def start_tag(self) -> None:
        self._wake_game("tag")
        self.say.append(("pet_say_run", {}))
        self.start("ready", 1.2, "surprise")

    def _wake_game(self, game: str) -> None:
        self.game, self.game_t = game, 0.0
        self._cursor_off = 0.0
        self.critter = None

    def _free(self) -> bool:
        return self.game is None and self.act not in LOOSE + ("air",)

    # ── mouse ─────────────────────────────────────────────────────────────

    def _on_screen(self, p) -> bool:
        return 0 <= p[0] < self.world.w and 0 <= p[1] < self.world.h

    def cursor(self, x: float, y: float) -> None:
        self.world.cursor = (x, y)
        self._cursor_moved = self.clock

    def press(self, x: float, y: float) -> bool:
        if self.game == "trial" and self._press_stone(x, y):
            return True
        b = self.ball
        if b and math.hypot(x - b.x, y - (b.y - b.r)) < b.r * 1.5:
            b.held, b.own = True, False
            self._press = ("ball", x, y, self.clock)
            self._trail.clear()
            return True
        if not self.hits(x, y):
            return False
        if self.act == "tucked":
            self._found()
            return True
        self._press = ("pet", x, y, self.clock)
        self._grab = (self.x - x, self.y - y)
        self._trail.clear()
        self._trail.append((self.clock, x, y))
        return True

    def drag(self, x: float, y: float) -> None:
        if not self._press:
            return
        what, px, py, _ = self._press
        self._trail.append((self.clock, x, y))
        if what == "ball" and self.ball:
            self.ball.x, self.ball.y = x, y + self.ball.r
        elif what == "pet" and self.game is None:
            if self.act != "held" and math.hypot(x - px, y - py) > 6:
                self.ground = self._ground_win = None
                self.start("held")
            if self.act == "held":
                # Hangs from the hand: the cursor holds it by the head.
                self.x, self.y = x, y + self.height * 0.72
                if len(self._trail) > 1 and abs(x - self._trail[-2][1]) > 1:
                    self.facing = 1 if x > self._trail[-2][1] else -1

    def _throw_speed(self) -> tuple[float, float]:
        pts = [p for p in self._trail if self.clock - p[0] < 0.14]
        if len(pts) < 2 or pts[-1][0] - pts[0][0] < 0.005:
            return 0.0, 0.0
        dt = pts[-1][0] - pts[0][0]

        def cap(v):
            return max(-THROW_MAX, min(THROW_MAX, v * THROW))
        return cap((pts[-1][1] - pts[0][1]) / dt), cap((pts[-1][2] - pts[0][2]) / dt)

    def release(self, x: float, y: float) -> None:
        if not self._press:
            return
        what, _px, _py, _at = self._press
        self._press = None
        vx, vy = self._throw_speed()
        if what == "ball":
            if self.ball:
                self.ball.held = False
                self.ball.resting = False
                self.ball.vx, self.ball.vy = vx, vy
                self.ball.age = 0.0
                if self._free():
                    self._fetch()
        elif self.act == "held":
            self.vx, self.vy = vx, vy
            self.start("air", anim="fall")
            self.provoke(1.5 if math.hypot(vx, vy) > 400 else 0.6)
        else:
            self.poke()

    def poke(self) -> None:
        """A plain click. What happens depends on how much it is bothered."""
        self._clicks.append(self.clock)
        if self.game == "trial":
            return self._trial_poke()
        if self.game or self.act == "air":
            return
        if self.stern:
            return self._stern_poke()
        if self.act == "gasp":
            return
        if self.act == "lurk":
            return self._caught_lurking()
        if self.act == "climb":              # startled, it lets go
            self._emit("bang", 0, 2)
            self._climb = None
            self.vx = self.vy = 0.0
            return self.start("air", anim="fall")
        n = sum(1 for c in self._clicks if self.clock - c < 2.5)
        if self.act in ("sleep", "nap", "tired"):
            self._emit("bang", 0, 2)
            self.start("surprise", 0.7, then="look")
        elif n >= 6:
            self._clicks.clear()
            for dx in (-10, 0, 10):
                self._emit("star", dx, 2)
            self.start("dizzy", 2.2, then="flee")
        elif n == 3:
            self.start("spin", 0.88, then="cheer")
        else:
            self._emit("heart", self.rng.uniform(-8, 8), 0)
            self.start("happy", 1.1)

    def hover(self, x: float, y: float) -> None:
        """The mouse passing over with no button down: stroking its fur."""
        s = self._stroke
        if not self.hits(x, y) or self._press or self.game or self.act in LOOSE + ("air", "vanish", "appear") + RAGE:
            s[4] = None
            return
        if self.clock - s[3] > 0.7 or s[4] is None:
            s[0], s[1], s[2] = 0.0, 0, 0
        elif x != s[4]:
            d = 1 if x > s[4] else -1
            s[0] += abs(x - s[4])
            if s[2] and d != s[2]:
                s[1] += 1
            s[2] = d
        s[3], s[4] = self.clock, x
        if s[1] >= 2 and s[0] > 24 * self.scale:
            if self.stern:
                return self._stern_stroke()
            if self.act != "love":
                self.start("love", 1.0)
            self.t = 0.0             # goes on for as long as the stroking does
            if self._every(0.45):
                self._emit("heart", self.rng.uniform(-10, 10), 0)

    def _throw_plane(self, way: int) -> None:
        """It glides off over the edge of the screen, and the pet looks after it."""
        self.critter = Critter("plane", self.x + way * 16 * self.scale, self.y - 18 * self.scale, dir=way)
        self.facing = way
        self.start("watch", 2.6, "idle")

    # ── the clock ─────────────────────────────────────────────────────────

    def update(self, dt: float) -> None:
        dt = min(dt, 1.2)
        self._dt = dt
        self.clock += dt
        self.t += dt
        self.anim_t += dt
        self._cool(dt)
        self._notice()
        self.paused = self.out_of_sight()
        if self.game and any(w.full for w in self.world.windows):
            self.game = None             # a film or a game has begun
            self.start("air", anim="fall")
            self.ground = self._ground_win = None
        if self.paused:
            if self.act != "sleep" and self.act != "air":
                self.start("sleep", 5)
            self.critter = None
            if self.act == "sleep":
                self.dur = self.t + 1.0
                return
        # Long steps (after a slow tick) are split, so nothing falls through.
        left = dt
        while left > 1e-6:
            step = min(left, 0.034)
            left -= step
            self._things(step)
            if self.act == "air":
                self._fly(step)
            elif self.act == "climb":
                self._climb_up(step)
            elif self.act == "lurk":
                self._lurking(step)
            elif self.act == "tucked":
                self._tucked(step)
            elif self.act not in LOOSE:
                self._stand()
                if self.act != "air":
                    self._move(step)
        self._leave_shadow()
        self._think()

    def _fly(self, dt: float) -> None:
        wd = self.world
        y0 = self.y
        self.vy = min(self.vy + GRAVITY * dt, FALL_MAX)
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.x < self.half or self.x > wd.w - self.half:
            self.x = min(max(self.x, self.half), wd.w - self.half)
            self.vx *= -0.2
        if self.vy > 0:
            if self.anim == "jump" and self.vy > 200:
                self.play("fall")
            for s in sorted(self.segments(), key=lambda s: s.y):
                if y0 <= s.y + 1 and self.y >= s.y and s.x0 - self.half * 0.3 <= self.x <= s.x1 + self.half * 0.3:
                    return self._land(s)
            if self.y > wd.h:
                return self._land(Seg(0, wd.w, wd.h))
        if self.then == "climb" and self._climb:
            win = self._climbed()
            if win and self.y - self.height * 0.5 <= win.y + win.h:
                self.start("climb", 60)        # got hold of the edge

    # ── climbing the side of a window ─────────────────────────────────────

    def _climbed(self) -> Win | None:
        return next((w for w in self.world.windows if w.id == self._climb[0]), None) \
            if self._climb and self.world.above else None

    def _ways(self) -> list[tuple]:
        """How to get onto something else from here: a step up or down, up the
        side of a window, or off the edge. Never by flying."""
        S, wd, g = self.scale, self.world, self.ground
        if g is None:
            return []
        out: list[tuple] = []
        for s in self.segments():
            if (s.id, s.x0) == (g.id, g.x0) or s.x1 - s.x0 < 2 * self.half:
                continue
            up = self.y - s.y
            near = min(max(self.x, s.x0 + self.half), s.x1 - self.half)
            if 0 < up <= 45 * S and abs(near - self.x) <= 40 * S:
                out.append(("leap", near, s.y))
            elif up > 0 and s.id and not s.dock:
                win = next(w for w in wd.windows if w.id == s.id)
                if self.y - (win.y + win.h) > 75 * S:
                    continue                     # hangs too high to reach
                for side, edge, end in ((-1, win.x, s.x0), (1, win.x + win.w, s.x1)):
                    if abs(edge - end) < 2 and self.half <= edge <= wd.w - self.half and g.x0 <= edge <= g.x1:
                        out.append(("climb", win.id, side))
        if g.id and not g.dock:
            out += [("down", x) for x in (g.x0 - self.half, g.x1 + self.half) if self.half < x < wd.w - self.half]
        return out

    def _go_climb(self, way: tuple, run: bool = False) -> None:
        self._climb = (way[1], way[2])
        self._tired_at = self.clock + 30
        win = self._climbed()
        self._walk_to(win.x if way[2] < 0 else win.x + win.w, run)
        self.dur = 30.0
        self.then = "climb"

    def _climb_up(self, dt: float) -> None:
        win = self._climbed()
        if win is None:
            return self._gasp()
        side = self._climb[1]
        self.x = win.x if side < 0 else win.x + win.w
        self.facing = -side
        self.y = min(self.y, win.y + win.h + self.height * 0.5) - 34 * self.scale * dt
        if self.y > win.y:
            return None
        self.x -= side * self.half * 0.7
        self.y = win.y
        seg = next((s for s in self.segments() if s.id == win.id and s.x0 <= self.x <= s.x1), None)
        self._climb = None
        if seg is None:
            self.vx = self.vy = 0.0
            return self.start("air", anim="fall")
        self._attach(seg)
        return self.start("land", 0.2)

    def _land(self, s: Seg) -> None:
        hard = self.vy
        self.y, self.vx, self.vy = s.y, 0.0, 0.0
        self._attach(s)
        if hard > 900 and self.character != "shade":      # it has some weight
            self.fx.append(("dust", self.x - self.half * 0.8, self.y - 4))
            self.fx.append(("dust", self.x + self.half * 0.8, self.y - 4))
        if self.then == "slam":
            return self._slam()
        if self.stern and hard > 2500 and self._press is None:
            self.provoke(0.6)
        if self._settle():
            return None
        if hard > 2500 and not self.stern:
            for dx in (-10, 0, 10):
                self._emit("star", dx, 2)
            self.start("dizzy", 2.4)
        else:
            self.start("land", 0.26 if hard > 900 else 0.16, then=self.then)

    def _attach(self, s: Seg) -> None:
        self.ground = s
        self._ground_win = next((w for w in self.world.windows if w.id == s.id), None) if s.id else None

    def _stand(self) -> None:
        """Keep both feet on the ground, wherever the ground went."""
        g = self.ground
        if g is None:
            self.start("air", anim="fall")
            return
        old = self._ground_win
        if old is not None:
            new = next((w for w in self.world.windows if w.id == old.id), None)
            if new is not None and new != old:
                dx, dy = new.x - old.x, new.y - old.y
                if abs(dx) + abs(dy) < 500:      # carried along by a moving window
                    self.x += dx
                    self.y += dy
                    self.target += dx
                    self._ground_win = new
                    self._ride(dx, dy)
                    if self.act == "air":        # shaken off
                        return
            elif new is None and self.act != "sleep":
                return self._gasp()
        segs = self.segments()
        here = [s for s in segs if s.id == g.id and s.x0 - self.half * 0.6 <= self.x <= s.x1 + self.half * 0.6
                and abs(s.y - self.y) < 6]
        if not here:
            self.ground = self._ground_win = None
            self.vx = self.vy = 0.0
            self.start("air", anim="fall")
            return
        self.y = here[0].y
        self._attach(here[0])
        if not g.id:
            # A panel slid in over the pet's feet: hop up onto it.
            dock = next((s for s in segs if s.dock and s.x0 < self.x < s.x1 and s.y < self.y - 4), None)
            if dock:
                self.leap(self.x, dock.y)

    def _go(self, x: float, speed: float, dt: float) -> bool:
        """Move along the ground towards x. True once there, or stuck."""
        dx = x - self.x
        if abs(dx) <= max(2.0, speed * dt):
            self.x = min(max(x, self.half), self.world.w - self.half)
            return True
        self.facing = 1 if dx > 0 else -1
        nx = self.x + self.facing * speed * dt
        if nx < self.half or nx > self.world.w - self.half:
            self.x = min(max(nx, self.half), self.world.w - self.half)
            return True
        self.x = nx
        g = self.ground
        if g and g.id and not g.x0 - self.half * 0.4 <= nx <= g.x1 + self.half * 0.4:
            then = self.then                 # walked off the edge of a window
            self.vx, self.vy = self.facing * speed, 0.0
            self.ground = self._ground_win = None
            self.start("air", anim="fall")
            self.then = then
        return False

    def _move(self, dt: float) -> None:
        S = self.scale
        if self.act == "walk":
            if self._go(self.target, self.speed, dt) and self.act == "walk":
                self.t = self.dur + 1
        elif self.act == "slide":            # fast at first, then it runs out
            left = max(0.0, 1.0 - self.t / self.dur)
            self._go(self.x + self.facing * 9999, 165 * S * left, dt)
            if left > 0.35 and self._every(0.1):
                self.fx.append(("dust", self.x - self.facing * self.half * 1.5, self.y - 2))
        elif self.act == "charge":
            edge = self._ram_edge()
            if self._go(self.x + self.facing * 9999 if edge is None else edge, 125 * S, dt):
                if edge is not None:
                    self.facing = -self._ram[1]
                    self._bump(self._ram[0], self.facing, 0)
                self._ram = None
                self._dust()                 # the wall gave way, not he
                self.start("idle", self.rng.uniform(1.0, 1.8))
            elif self._every(0.12):
                self.fx.append(("dust", self.x - self.facing * self.half, self.y - 4))
        elif self.act == "rush":
            self._rush(dt)
        elif self.act == "stalk":
            self._stalk(dt)
        elif self.act == "rite":
            self._rite(dt)
        elif self.act == "storm":
            cur = self.world.cursor
            if cur is None or self._go(cur[0], 105 * S, dt):
                if self.act == "storm":
                    self.t = self.dur + 1
            elif self._every(0.12):
                self.fx.append(("dust", self.x - self.facing * self.half, self.y - 4))
        elif self.act == "fetch" and self.ball:
            b = self.ball
            if b.held:
                self.play("jump" if int(self.t * 3) % 2 else "idle")
                self._go(b.x, 60 * S, dt)
                return
            self.play("run")
            above = self.y - b.y
            near = self._go(b.x - self.facing * 6 * S, 80 * S, dt)
            if self.act != "fetch":
                return
            if abs(b.x - self.x) < 14 * S and abs(above) < self.height * 0.8:
                self._kick(b)
            elif near and self.height * 0.5 < above < 60 * S:
                self.leap(b.x, b.y)
                self.then = "fetch"
        elif self.act == "tosnack" and self.snacks:
            s = min(self.snacks, key=lambda s: abs(s.x - self.x))
            there = self._go(s.x - self.facing * 5 * S, 70 * S, dt)
            if self.act == "tosnack" and there and s.vy == 0 and abs(s.y - self.y) < self.height:
                self.snacks.remove(s)
                self.meal = s.kind
                self.start("eat", 1.8)
        elif self.act == "tag":
            self._chase(dt)
        elif self.act in SCENES:
            self._hobby_step(dt)

    def _kick(self, b: Thing) -> None:
        """Send the ball on — towards the cursor, if the user is playing."""
        cur = self.world.cursor
        d = self.facing
        if not b.own and cur and self._on_screen(cur) and abs(cur[0] - self.x) > 60:
            d = 1 if cur[0] > self.x else -1
        if b.x < 60:
            d = 1
        elif b.x > self.world.w - 60:
            d = -1
        b.vx = d * self.rng.uniform(280, 480)
        b.vy = -self.rng.uniform(480, 850)
        b.resting = False
        self._kicks -= 1
        self.fx.append(("dust", b.x, b.y - 6))
        if self._kicks <= 0:
            if b.own:                        # enough; puts its own ball away
                self.fx.append(("dust", b.x, b.y - b.r))
                self.ball = None
            self.start("happy", 1.2)

    def _chase(self, dt: float) -> None:
        S, cur = self.scale, self.world.cursor
        self.game_t += dt
        if cur is None or not self._on_screen(cur):
            self._cursor_off += dt
            self.play("idle")
            if self._cursor_off > 4:
                self.game = None
                self.say.append(("pet_say_gone", {}))
                self.start("sit", 2)
            return
        self._cursor_off = 0.0
        speed = (62 + 1.5 * self.game_t) * S      # it warms up as it goes
        self.play("run")
        self._go(cur[0], speed, dt)
        if self.act != "tag":
            self.then = "tag"
            return
        up = self.y - self.height * 0.5 - cur[1]
        if abs(cur[0] - self.x) < 45 * S and up > self.height * 0.5:
            reach = min(up, (55 + 4 * self.game_t) * S)
            self.leap(cur[0], self.y)
            self.vy = -math.sqrt(2 * GRAVITY * reach)
            self.vx = (cur[0] - self.x) / max(0.15, -self.vy / GRAVITY)
            self.then = "tag"

    def _tag_check(self) -> None:
        cur = self.world.cursor
        if cur and math.hypot(cur[0] - self.x, cur[1] - (self.y - self.height * 0.5)) < 15 * self.scale:
            secs = round(self.game_t, 1)
            best = secs > self.records.get("tag", 0)
            if best:
                self.records["tag"] = secs
            self.game = None
            self.say.append(("pet_say_best" if best else "pet_say_caught", {"s": secs}))
            self._emit("star", 0, 0)
            if self.act == "air":
                self.then = "cheer"
            else:
                self.start("happy", 1.8)
        elif self.game_t >= TAG_LIMIT:
            self.records["tag"] = max(self.records.get("tag", 0), TAG_LIMIT)
            self.game = None
            self.say.append(("pet_say_giveup", {}))
            if self.act != "air":
                self.start("dizzy", 2.5)

    def _things(self, dt: float) -> None:
        segs = None
        for th in ([self.ball] if self.ball else []) + self.snacks:
            th.age += dt
            if th.held:
                continue
            segs = segs or self.segments()
            y0 = th.y
            if th.resting and any(abs(s.y - th.y) < 2 and s.x0 <= th.x <= s.x1 for s in segs):
                continue
            th.resting = False
            th.vy += GRAVITY * 0.7 * dt
            th.x += th.vx * dt
            th.y += th.vy * dt
            th.turn += th.vx * dt / (th.r * 0.8)
            if th.x < th.r or th.x > self.world.w - th.r:
                th.x = min(max(th.x, th.r), self.world.w - th.r)
                th.vx *= -0.7
            if th.vy <= 0:
                continue
            for s in sorted(segs, key=lambda s: s.y):
                if y0 <= s.y + 1 and th.y >= s.y and s.x0 <= th.x <= s.x1 or (not s.id and th.y >= s.y):
                    th.y = s.y
                    bounce = 0.52 if th.kind == "ball" else 0.25
                    th.vy = -th.vy * bounce if th.vy > 150 else 0.0
                    th.vx *= 0.985 if th.vy == 0 else 0.93
                    if th.vy == 0 and abs(th.vx) < 14:
                        th.vx, th.resting = 0.0, True
                    break
        c = self.critter
        if c:                            # quick at first, then a long glide upwards
            c.t += dt
            c.x += c.dir * (115 + 95 * math.exp(-c.t * 1.6)) * self.scale * dt
            c.y += (6 - 17 * min(1.0, c.t) + 9 * math.sin(c.t * 2.2)) * self.scale * dt
            if not -60 < c.x < self.world.w + 60:
                self.critter = None

    def _think(self) -> None:
        a = self.act
        if self.game == "tag" and a not in ("ready", "held"):
            if a == "air":
                self.game_t += self._dt
            self._tag_check()
            a = self.act
        if a == "dance" and self._every(0.7):
            self._emit("note", self.rng.choice((-15, 15)), 4)
        elif a == "sleep" and self._every(2.2):
            self._emit("zzz", 12, 10)
        elif a == "dizzy" and self._every(0.6):
            self._emit("star", self.rng.uniform(-12, 12), 0)
        if a == "gasp" and self.t > 0.35:
            self.play("run")                 # legs first
        elif a == "yarn":
            line = self.string()
            self._string_end = (line[2], line[3]) if line and self.t < self.dur * 0.7 else self._string_end
        if a == "idle":
            cur = self.world.cursor
            if cur and abs(cur[0] - self.x) > self.half and self._on_screen(cur):
                self.facing = 1 if cur[0] > self.x else -1
            # A new ball or snack gets its attention at once.
            if self.snacks or (self.ball and not self.ball.resting and not self.ball.held):
                self.t = self.dur + 1
        if a in ("sentry", "scout", "vigil"):
            self._keep_watch()
        elif a in ("dare", "paw") and self._every(0.35):
            self._face_cursor()
            self.fx.append(("dust", self.x - self.facing * self.half, self.y - 4))
        elif a == "mark" and self._every(0.3):
            win = self._on_window()
            if win:
                self.fx.append((f"rune{self.rng.randrange(3)}", win.x + win.w * min(1.0, self.t / 3), win.y))
        if a in ("air", "held", "tag"):
            return
        if self.ball and self.ball.own and self.ball.age > 26 and a != "fetch":
            self.fx.append(("dust", self.ball.x, self.ball.y - self.ball.r))
            self.ball = None
        if (a == "fetch" and not self.ball) or (a == "tosnack" and not self.snacks):
            return self.start("idle", 0.8)
        if self.t < self.dur:
            return
        self._finish(a)

    def _finish(self, a: str) -> None:
        then, self.then = self.then, None
        if a == "ready":
            if self.game == "tag":
                return self.start("tag", anim="run")
            return self._hide_next()
        if a in SCENES:
            return self._hobby_done(a)
        if a == "eat":
            self._emit("heart", 0, 0)
            self.anger = 0.0                 # food settles most things
            return self.start("happy", 1.0)
        if a == "gasp":
            return self.start("air", anim="fall")
        if a == "vanish":
            return self._pop_up() if self.game == "trial" else self._loom() if self._looming else self._reappear()
        if a == "yarn" and self.ball is None and self._string_end and self.rng.random() < 0.35:
            x, y = self._string_end          # oops
            self.ball = Thing("ball", x, y + 6 * self.scale, 6.0 * self.scale, own=True)
            return self.start("surprise", 0.7)
        if a == "sleep" and self.dur > 1:
            return self.start("idle" if self.stern else "stretch", 1.1)
        if then == "gameover":
            self.game = None
            return self.choose()
        if then == "tuck" and self.game == "hide":
            return self._tuck_in()
        if then and self._window_next(then):
            return None
        if then and self._stern_next(then):
            return None
        if then == "nap":
            pace = _PACE.get(self.world.activity, 1.0)
            return self.start("sleep", self.rng.uniform(8, 16) * pace)
        if then == "climb":
            win = self._climbed()
            edge = win and (win.x if self._climb[1] < 0 else win.x + win.w)
            if win and self.clock < self._tired_at and abs(edge - self.x) < self.half:
                if self.y - self.height * 0.5 <= win.y + win.h:
                    return self.start("climb", 60)
                self.leap(edge, win.y + win.h + self.height * 0.35)
                self.then = "climb"
                return None
            self._climb = None
            return self.choose()
        if then == "look":
            return self.start("idle", self.rng.uniform(1.5, 3))
        if then == "slide":
            return self.start("slide", 1.1, then="cheer")
        if then == "cheer":
            return self.start("happy", 1.1)
        if then == "stars":
            return self.start("dizzy", 2.0)
        if then == "flee":
            far = self.half * 2 if self.x > self.world.w / 2 else self.world.w - self.half * 2
            return self._walk_to(far, run=True)
        if then == "tag" and self.game == "tag":
            return self.start("tag", anim="run")
        if then == "fetch" and self.ball and self.clock < self._tired_at:
            return self.start("fetch", 10, "run")
        return self.choose()

    # ── what to draw ──────────────────────────────────────────────────────

    def frame(self, animations: dict) -> int:
        """Which frame of the current animation to show."""
        if self.anim == "idle":
            if self.anim_t >= self._blink_at:
                if self.anim_t >= self._blink_at + 0.14:
                    self._blink_at = self.anim_t + self.rng.uniform(1.6, 4.5)
                return 1
            if self._blink_at > self.anim_t + 6:
                self._blink_at = self.anim_t + 2.0
            return 2 + int(self.anim_t * 1.6) % 2
        if self.anim == "sentry":
            return self._sentry_frame()
        a = animations[self.anim]
        i = int(self.anim_t * 1000 / a["ms"])
        return min(i, a["frames"] - 1) if self.anim in ("land", "stretch", "glitch", "unglitch") else i % a["frames"]

    def delay_ms(self) -> int:
        """How long until the next update. Moving needs every frame;
        a sleeping pet needs one, and out of sight almost none."""
        if self.paused and self.act == "sleep":
            return 1500
        ball_moving = self.ball is not None and (self.ball.held or not self.ball.resting)
        if self.act in ("air", "held", "walk", "fetch", "tosnack", "charge", "slide", "tag", "climb",
                        "yarn", "gasp", "cling", "storm", "rush", "stalk") \
                or ball_moving or self.critter or any(not s.resting for s in self.snacks):
            return MOVING
        if self.act == "sleep":
            return 450
        if self.act in ("sit", "sentry", "scout", "vigil"):
            return 200
        if self.act in BUSY or (self.act in SCENES and min(self.t, self.dur - self.t) < 0.45):
            return MOVING
        if self.act in ("lurk", "tucked") and self._lurk["phase"] not in ("wait", "move", "creep"):
            return 70 if self.act == "tucked" and self._lurk["phase"] == "still" and self._lurk["out"] == 0.3 else MOVING
        return 70
