"""Hide and seek. The pet goes to its hiding place on its own feet: it runs,
climbs a window and slips behind it, ducks below the edge of the screen, leaves
over its side, or crawls under a box. A little of it always sticks out. Find it
once and you have won; take too long and it has.

A part of brain.Pet. While the game runs the pet is over the windows, whatever
the setting says, or there would be nothing to hide behind.
"""
from __future__ import annotations

HIDE_LIMIT = 75.0           # seconds to find it
MOVE_AFTER = (20.0, 28.0)   # not found for this long: it looks for a better place
SHOWING = 0.3               # how much of it can be seen in its hiding place


class HideAndSeek:
    def start_hide(self) -> None:
        self._wake_game("hide")
        self.world.above = True
        self.hide = {"moves": 0, "since": None, "end": None}
        self.say.append(("pet_say_hide", {}))
        self.start("ready", 1.4, "back")

    # ── getting there ─────────────────────────────────────────────────────

    def _hide_next(self) -> None:
        """The next leg of the way to a hiding place."""
        h, rng, wd, half = self.hide, self.rng, self.world, self.half
        g = self.ground
        if g is None:
            return self.start("air", anim="fall")
        if h["end"]:
            return self.start("happy", 2.2, then="gameover")
        win = self._on_window()
        climbs = [w for w in self._ways() if w[0] == "climb"]
        if win and win.h > self.height * 1.2 and (h["moves"] >= 2 or not climbs or rng.random() < 0.7):
            return self._tuck(win.id, "top", self.x - win.x)
        if climbs and h["moves"] < 3 and rng.random() < 0.85:
            h["moves"] += 1
            return self._go_climb(rng.choice(climbs), run=True)
        h["moves"] += 1
        if win:                              # too small to hide anything: get off it
            down = [w[1] for w in self._ways() if w[0] == "down"]
            if down:
                return self._hide_run(rng.choice(down), None)
            return self._tuck(win.id, "top", self.x - win.x)
        spots = ["down", "down", "box"]
        spots += ["left"] * 2 if g.x0 <= half else []
        spots += ["right"] * 2 if g.x1 >= wd.w - half else []
        spot = rng.choice([s for s in spots if s != h.get("last")] or spots)
        h["last"] = spot
        if spot in ("left", "right"):
            return self._hide_run(half if spot == "left" else wd.w - half, spot)
        away = rng.uniform(70, 260) * self.scale * rng.choice((-1, 1))
        x = min(max(self.x + away, max(g.x0, half * 2)), min(g.x1, wd.w - half * 2))
        return self._hide_run(x, spot)

    def _hide_run(self, x: float, spot: str | None) -> None:
        self._walk_to(x, run=True)
        self.speed, self.dur = 105.0 * self.scale, 40.0
        self.hide["spot"] = spot
        self.then = "tuck" if spot else None

    def _tuck_in(self) -> None:
        """Arrived: slip into the place it ran to."""
        spot, g = self.hide.get("spot"), self.ground
        if g is None or not spot:
            return self._hide_next()
        if spot == "left":
            return self._tuck("left", "right", self.y)
        if spot == "right":
            return self._tuck("right", "left", self.y)
        if spot == "box":
            self.hide["box"] = (self.x, self.y)
            self._dust()
            return self._tuck("box", "top", self.x)
        dock = self._win(g.id) if g.id else None
        return self._tuck(dock.id if dock else "floor", "top", self.x - (dock.x if dock else 0.0))

    def _tuck(self, place: str, side: str, at: float) -> None:
        if self.hide["since"] is None:
            self.hide["since"] = self.clock
        self._lurk = {"win": place, "side": side, "at": at, "out": 1.0, "phase": "in", "next": "move",
                      "until": 0.0, "leave": self.clock + self.rng.uniform(*MOVE_AFTER)}
        self.ground = self._ground_win = None
        self.start("tucked", 9999, "idle")

    # ── being there ───────────────────────────────────────────────────────

    def box(self) -> tuple[float, float, float, float] | None:
        """The box it sits in, all of which counts as finding it."""
        if self.act != "tucked" or self._lurk["win"] != "box":
            return None
        (x, y), S = self.hide["box"], self.scale
        return x - 16 * S, y - 20 * S, 32 * S, 20 * S

    def _tucked(self, dt: float) -> None:
        lk, h, rng, clock = self._lurk, self.hide, self.rng, self.clock
        win = self._place(lk["win"])
        window = win is not None and self._win(win.id) is not None and not win.dock
        if win is None or (window and win.y < self.height * 0.8):
            return self._gasp()
        if h["end"] is None and clock - h["since"] > HIDE_LIMIT:
            h["end"] = "lost"
            self.say.append(("pet_say_unfound", {}))
        if h["end"] and lk["phase"] not in ("in", "up"):
            self._come_out(window)
        phase = lk["phase"]
        if phase == "in":
            lk["out"] = max(0.0, lk["out"] - dt / 0.25)
            if lk["out"] <= 0:
                lk["phase"], lk["until"] = lk["next"], clock + rng.uniform(0.5, 1.5)
                if lk["next"] == "up" and window:
                    lk["side"], lk["at"] = "top", min(max(lk["at"], self.half), win.w - self.half)
        elif phase == "move" and clock >= lk["until"]:
            # Out of sight it creeps along to another spot, and that takes as
            # long as the way there does.
            x0, y0 = self.x, self.y
            if window:
                win = self._new_spot(win, wander=True)
            elif lk["win"] not in ("left", "right", "box"):
                lk["at"] = min(max(lk["at"] + rng.uniform(-1, 1) * 170 * self.scale, self.half * 1.5),
                               win.w - self.half * 1.5)
            self._stand_behind(win)
            way = abs(self.x - x0) + abs(self.y - y0)
            lk["phase"], lk["until"] = "creep", clock + 0.4 + way / (90 * self.scale)
        elif phase == "creep" and clock >= lk["until"]:
            lk["phase"], lk["until"] = "still", clock + rng.uniform(3, 6)
        elif phase == "still":
            lk["out"] = min(SHOWING, lk["out"] + dt / 0.6) if lk["out"] < SHOWING \
                else max(SHOWING, lk["out"] - dt / 0.5)
            if clock >= lk["leave"]:
                h["moves"] = 0
                self._come_out(window)
            elif clock >= lk["until"]:
                lk["phase"], lk["until"] = "peek", clock + 1.2
        elif phase == "peek":
            lk["out"] = min(0.6, lk["out"] + dt / 0.4)
            if clock >= lk["until"]:
                lk["phase"], lk["until"] = "still", clock + rng.uniform(3, 7)
        elif phase == "up":
            lk["out"] = min(1.0, lk["out"] + dt / 0.35)
        self._stand_behind(win)
        if lk["phase"] == "up" and lk["out"] >= 1.0:
            self._hide_over()

    def _come_out(self, window: bool) -> None:
        lk = self._lurk
        if window and lk["side"] != "top":
            lk["phase"], lk["next"] = "in", "up"     # round the back, then up
        else:
            lk["phase"] = "up"

    def _hide_over(self) -> None:
        """Out in the open again: the game has ended, or it moves on."""
        self.x = min(max(self.x, self.half), self.world.w - self.half)
        seg = next((s for s in self.segments() if s.x0 <= self.x <= s.x1 and abs(s.y - self.y) < 4), None)
        if seg is None:
            self.vx = self.vy = 0.0
            return self.start("air", anim="fall")
        self._attach(seg)
        return self._hide_next()

    def _found(self) -> None:
        if self.hide["end"]:
            return
        secs = round(self.clock - self.hide["since"], 1)
        best = secs < self.records.get("hide_time", 1e9)
        if best:
            self.records["hide_time"] = secs
        self.hide["end"] = "found"
        self.say.append(("pet_say_found_best" if best else "pet_say_found", {"s": secs}))
        self.fx.append(("star", min(max(self.x, 20.0), self.world.w - 20), min(max(self.y - self.height, 20.0), self.world.h - 30)))
