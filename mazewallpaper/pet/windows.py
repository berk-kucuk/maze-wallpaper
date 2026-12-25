"""What the pet does with windows: sit on their edges, hold on while they are
dragged, look into new ones, hide behind them and bump them.

A part of brain.Pet, in a file of its own. Everything here happens only while
the pet may be on top of windows. It never closes, minimizes or moves a window;
the Minotaur's bump asks for a shake of a few pixels (`bumps`), which the KWin
script undoes, and never on the window being used.
"""
from __future__ import annotations

import math
from collections import deque

# How far a sitting pet's legs reach below the edge, in pixels of the drawing.
SINK = 4
CLING_SPEED = 850.0         # px/s: a window dragged faster than this is a ride
CURIOUS_EVERY = 25.0        # seconds between two looks at new windows
# Acts in which the pet is where the act puts it, not on any ground.
LOOSE = ("held", "climb", "lurk", "tucked", "gasp")


class WindowPlay:
    def _init_windows(self) -> None:
        self.bumps: list[tuple[str, int, int]] = []     # (window, dx, dy) to shake
        self._known: set[str] | None = None             # windows seen so far
        self._curious_at = 0.0
        self._look_at = ""
        self._moved_at = 0.0
        self._turns: deque[float] = deque(maxlen=6)     # when the dragging changed direction
        self._turn_dir = [0, 0]
        self._ram: tuple[str, int] | None = None        # (window, side)
        self._lurk: dict = {}

    def _win(self, wid: str):
        return next((w for w in self.world.windows if w.id == wid), None) if self.world.above else None

    def _on_window(self):
        """The window it stands on, if it is one."""
        g = self.ground
        return self._win(g.id) if g and g.id and not g.dock else None

    @property
    def drawn_y(self) -> float:
        """Where its feet are drawn: a little below its ground when its legs
        hang over an edge, above it on its seat."""
        return self.y - self.seat * self.scale + (SINK * self.scale if self.act in ("dangle", "yarn") else 0)

    # ── choosing ──────────────────────────────────────────────────────────

    def _window_options(self) -> dict[str, float]:
        if not self.world.above:
            return {}
        out: dict[str, float] = {}
        win = self._on_window()
        if win:
            out["dangle"] = 4.0
            if win.h > self.height * 1.3:
                out["lurk"] = 2.2
            if self.character == "mino" and win.h > self.height:
                out["yarn"] = 2.6
            if self.character == "minotaur" and not win.active:
                out["stomp"] = 1.8
        if self.character == "minotaur" and self._rammable():
            out["ram"] = 2.2
        if self.stern:                  # no dangling legs, no knocking
            out.pop("dangle", None)
        elif self._in_front():
            out["knock"] = 0.8
        return out

    def _do_window(self, pick: str) -> None:
        rng = self.rng
        win = self._on_window()
        if pick == "dangle":
            self.start("dangle", rng.uniform(5, 11), then="nod" if rng.random() < 0.3 else None)
        elif pick == "yarn":
            self._string_end = None
            self.start("yarn", rng.uniform(6, 9), "fish")
        elif pick == "lurk":
            self._begin_lurk(win)
        elif pick == "stomp":
            self.start("aim", 0.45, "charge", then="stomp")
        elif pick == "ram":
            self._begin_ram(*rng.choice(self._rammable()))
        elif pick == "knock":
            self._go_knock(rng.choice(self._in_front()))

    # ── a new window ──────────────────────────────────────────────────────

    def _notice(self) -> None:
        """Look up when a window opens. One at a time: a whole desktop full of
        them appearing is not news, it is a switch of desktops."""
        ids = {w.id for w in self.world.windows if not w.dock}
        if self._known is None:
            self._known = ids
            return
        new = ids - self._known
        if not new:
            return
        self._known |= new
        if len(new) > 1 or not self.world.above or self.game or self.snacks or self.clock < self._curious_at \
                or self.act not in ("idle", "walk", "sit", "dangle", "back", "spin", "stretch", "sentry", "scout", "vigil"):
            return
        self._curious_at = self.clock + CURIOUS_EVERY
        self._look_at = new.pop()
        win = self._win(self._look_at)
        self.facing = 1 if win.x + win.w / 2 > self.x else -1
        if self.stern:                  # takes note of it, no more
            return self.start("idle", self.rng.uniform(2, 3.5))
        self._emit("bang", 0, 2)
        self.start("surprise", 0.7, then="inspect")

    def _in_front(self) -> list:
        """Windows the pet can stand in front of without leaving its ground."""
        g = self.ground
        if g is None:
            return []
        return [w for w in self.world.windows if not w.dock and not w.full and w.id != g.id
                and w.y < self.y - self.height * 0.5 and w.y + w.h > self.y - self.height * 0.75
                and min(w.x + w.w, g.x1, self.world.w) - max(w.x, g.x0, 0.0) > 3 * self.half]

    def _go_knock(self, win) -> None:
        g = self.ground
        a, b = max(win.x, g.x0, 0.0) + self.half, min(win.x + win.w, g.x1, self.world.w) - self.half
        self._look_at = win.id
        self._walk_to(min(max(self.x, a), b) if a <= self.x <= b else self.rng.uniform(a, b))
        self.then = "knock"

    # ── being dragged along ───────────────────────────────────────────────

    def _ride(self, dx: float, dy: float) -> None:
        """The window under its feet moved by this much."""
        gap = min(max(self.clock - self._moved_at, 0.016), 0.2)
        self._moved_at = self.clock
        for axis, d in enumerate((dx, dy)):
            if abs(d) > 5:
                way = 1 if d > 0 else -1
                if self._turn_dir[axis] == -way:
                    self._turns.append(self.clock)
                self._turn_dir[axis] = way
        if self.game or self._press:
            return
        if math.hypot(dx, dy) / gap > CLING_SPEED:
            if self.act != "cling":
                self.start("cling", 0.6)
            self.t = 0.0             # holds on until it calms down
        if self.act == "cling" and sum(1 for c in self._turns if self.clock - c < 1.6) >= 5:
            self._turns.clear()      # shaken off
            self.ground = self._ground_win = None
            self.vx = 260.0 if dx > 0 else -260.0
            self.vy = -600.0
            if self.stern:
                self.start("air", anim="fall")
                self.provoke(1.6)
                return
            self._emit("bang", 0, 2)
            self.start("air", anim="fall", then="stars")

    # ── the floor is gone ─────────────────────────────────────────────────

    def _gasp(self) -> None:
        """Its window vanished. As everybody knows, you only fall once you
        have noticed."""
        self.ground = self._ground_win = None
        self.vx = self.vy = 0.0
        if self.stern:
            return self.start("air", anim="fall")
        self._emit("bang", 0, 2)
        self.start("gasp", 0.85, "surprise")

    # ── hide behind a window and peek over it ─────────────────────────────

    def _begin_lurk(self, win) -> None:
        self._lurk = {"win": win.id, "side": "top", "at": self.x - win.x, "out": 1.0, "phase": "in",
                      "until": 0.0, "left": self.rng.randint(2, 4)}
        self.ground = self._ground_win = None
        self.start("lurk", 60, "idle")

    def clip(self) -> tuple[float, float, float, float] | None:
        """The part of the screen the pet can be seen in while it is behind a
        window: everything beyond the edge it peeks over."""
        if self.act not in ("lurk", "tucked"):
            return None
        win = self._place(self._lurk["win"])
        if win is None:
            return None
        wd, side = self.world, self._lurk["side"]
        if side == "left":
            return 0.0, 0.0, max(win.x, 0.0), wd.h
        if side == "right":
            return win.x + win.w, 0.0, max(wd.w - win.x - win.w, 0.0), wd.h
        return 0.0, 0.0, wd.w, max(win.y, 0.0)

    def _place(self, name: str):
        """What it hides behind, as a rectangle: a window, a panel, a box, or
        everything beyond an edge of the screen."""
        wd = self.world
        make = type(wd).rect
        if name == "floor":
            return make(name, 0.0, wd.h, wd.w, 900.0)
        if name == "left":
            return make(name, -900.0, 0.0, 900.0, wd.h)
        if name == "right":
            return make(name, wd.w, 0.0, 900.0, wd.h)
        if name == "box":
            return make(name, 0.0, self.hide["box"][1] - 9 * self.scale, wd.w, 900.0)
        return self._win(name)

    def _new_spot(self, win, wander: bool = False):
        """Somewhere else along the same window, where nothing is in the way.
        When it wanders, also along another window that touches this one."""
        if wander:
            near = [w for w in self.world.windows if not w.dock and not w.full and w.y > self.height * 0.8
                    and w.h > self.height * 1.2 and w.w > 3 * self.half
                    and w.x < win.x + win.w and win.x < w.x + w.w and w.y < win.y + win.h and win.y < w.y + w.h]
            win = self.rng.choice(near) if near else win
            self._lurk["win"] = win.id
        lk, H, rng = self._lurk, self.height, self.rng
        over = []
        for w in self.world.windows:
            if w.id == win.id:
                break
            over.append(w)

        def clear(x0, y0, x1, y1):
            return x0 >= 0 and x1 <= self.world.w and y0 >= 0 and \
                not any(w.x < x1 and w.x + w.w > x0 and w.y < y1 and w.y + w.h > y0 for w in over)
        for _ in range(12):
            side = rng.choice(("top", "top", "left", "right"))
            if side == "top":
                at = rng.uniform(self.half, win.w - self.half)
                x = win.x + at
                if clear(x - self.half, win.y - H * 0.7, x + self.half, win.y + 4):
                    break
            else:
                at = rng.uniform(H, max(H, win.h - 4))
                x = win.x if side == "left" else win.x + win.w
                if win.h >= H and clear(x - self.half * 1.3, win.y + at - H, x + self.half * 1.3, win.y + at) \
                        and win.y + at <= self.world.h:
                    break
        else:
            side, at = "top", min(max(lk["at"], self.half), win.w - self.half)
        lk["side"], lk["at"] = side, at
        return win

    def _stand_behind(self, win) -> None:
        """Put the pet where its hiding place, and how far it is out, say."""
        lk = self._lurk
        out, side = lk["out"], lk["side"]
        if side == "top":
            at = min(lk["at"], win.w - self.half)
            self.x, self.y = win.x + at, win.y + self.height * (1 - out)
        elif win.id in ("left", "right"):
            s = -1 if side == "left" else 1
            self.x = (win.x if s < 0 else win.x + win.w) + s * self.half * (2.2 * out - 1.2)
            self.y = lk["at"]
        else:
            s = -1 if side == "left" else 1
            self.x = (win.x if s < 0 else win.x + win.w) + s * self.half * (1.9 * out - 1.2)
            self.y = win.y + min(lk["at"], win.h)

    def _lurking(self, dt: float) -> None:
        lk = self._lurk
        win = self._win(lk["win"])
        if win is None or win.y < self.height * 0.8:
            return self._gasp()
        phase, rng = lk["phase"], self.rng
        if phase == "in":
            lk["out"] = max(0.0, lk["out"] - dt / 0.16)
            if lk["out"] <= 0:
                lk["phase"], lk["until"] = "wait", self.clock + rng.uniform(0.6, 1.6)
        elif phase == "wait" and self.clock >= lk["until"]:
            if lk["left"] <= 0:
                lk["phase"], lk["side"] = "up", "top"
                lk["at"] = min(max(lk["at"], self.half), win.w - self.half)
            else:
                lk["left"] -= 1
                self._new_spot(win)
                lk["phase"], lk["until"] = "look", self.clock + rng.uniform(1.6, 3.0)
        elif phase == "look":
            lk["out"] = min(0.62, lk["out"] + dt / 0.35)
            cur = self.world.cursor
            seen = cur and math.hypot(cur[0] - self.x, cur[1] - (self.y - self.height * 0.7)) < 26 * self.scale
            if self.clock >= lk["until"] or (seen and lk["out"] >= 0.62 and not self._press and rng.random() < dt * 1.5):
                lk["phase"] = "in"
        elif phase == "up":
            lk["out"] = min(1.0, lk["out"] + dt / 0.35)
        self._stand_behind(win)
        if phase == "up" and lk["out"] >= 1.0:
            seg = next((g for g in self.segments() if g.id == win.id and g.x0 <= self.x <= g.x1), None)
            if seg is None:
                return self.start("air", anim="fall")
            self._attach(seg)
            self.start("happy", 0.9)

    def _caught_lurking(self) -> None:
        self._emit("bang", 0, 2)
        self._lurk.update(left=0, phase="in")

    # ── the characters' own tricks ────────────────────────────────────────

    def string(self) -> tuple[float, float, float, float] | None:
        """Mino's yarn, let down over the edge: from its hands to the ball."""
        if self.act != "yarn" or self.ground is None:
            return None
        win = self._on_window()
        if win is None:
            return None
        most = min(24.0 * self.scale, win.h * 0.7)
        out = min(1.0, self.t / 1.4, max(0.0, self.dur - self.t) / 1.0)
        length = 3 * self.scale + most * out
        swing = 0.42 * math.sin(self.t * 3.1) * min(1.0, self.t / 2)
        x, y = self.x + self.facing * 6 * self.scale, self.y - 4 * self.scale
        return x, y, x + math.sin(swing) * length, y + math.cos(swing) * length

    def _rammable(self) -> list[tuple[str, int]]:
        """Window sides the Minotaur can run into from where it stands, with
        room for a run-up. Never the window being used."""
        g, out = self.ground, []
        if g is None:
            return out
        run = 60 * self.scale
        for w in self.world.windows:
            if w.dock or w.full or w.active or w.id == g.id:
                continue
            if not (w.y < self.y - self.height * 0.5 and w.y + w.h > self.y - self.height * 0.6):
                continue
            for side, edge in ((-1, w.x), (1, w.x + w.w)):
                a, b = sorted((edge, edge + side * run))
                if a >= max(g.x0, self.half) and b <= min(g.x1, self.world.w - self.half):
                    out.append((w.id, side))
        return out

    def _begin_ram(self, wid: str, side: int) -> None:
        win = self._win(wid)
        self._ram = (wid, side)
        edge = win.x if side < 0 else win.x + win.w
        self._walk_to(edge + side * self.rng.uniform(55, 60) * self.scale)
        self.then = "aim"

    def _ram_edge(self) -> float | None:
        win = self._win(self._ram[0]) if self._ram else None
        if win is None:
            return None
        side = self._ram[1]
        return (win.x if side < 0 else win.x + win.w) + side * self.half * 0.8

    def _bump(self, wid: str, dx: int, dy: int) -> None:
        win = self._win(wid)
        if win is not None and not win.active:
            self.bumps.append((wid, dx, dy))

    def _slam(self) -> None:
        win = self._on_window()
        if win:
            self._bump(win.id, 0, 1)
        for dx in (-10, 10):
            self.fx.append(("dust", self.x + dx * self.scale, self.y - 4))
        self.start("land", 0.3, then="cheer")

    # ── what follows what ─────────────────────────────────────────────────

    def _window_next(self, then: str) -> bool:
        """Carry on with something that takes more than one act."""
        win = self._on_window()
        if then == "nod":
            self.start("sleep", self.rng.uniform(8, 14))
        elif then == "inspect":
            target = next((w for w in self._in_front() if w.id == self._look_at), None)
            if target:
                self._go_knock(target)
            else:
                self.start("idle", self.rng.uniform(1.2, 2.2))
        elif then == "knock":
            if not any(w.id == self._look_at for w in self._in_front()):
                return False
            self.say.append(("pet_say_knock", {}))
            self.start("knock", 1.7, then="listen")
        elif then == "listen":
            self.start("back", 1.2)
        elif then == "aim":
            edge = self._ram_edge()
            if edge is None:
                return False
            self.facing = 1 if edge > self.x else -1
            self.start("aim", 0.5, "charge", then="ram")     # scrapes the ground first
        elif then == "ram":
            if self._ram_edge() is None:
                return False
            self.start("charge", 3)
        elif then == "stomp":
            if win is None:
                return False
            self.leap(self.x, self.y)
            self.vy *= 1.5
            self.then = "slam"
        else:
            return False
        return True
