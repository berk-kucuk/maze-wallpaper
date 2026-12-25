"""The two in cloaks. Shade stands for going unseen: it leaves no footprints,
only a shadow for a moment, fades while the session is anonymous, and is
somewhere else when clicked. Echo stands guard: it never dozes off by itself,
follows the cursor from its post, and its eyes burn brighter while the machine
thinks.

A part of brain.Pet. What they notice comes from signals.py, through the world.
"""
from __future__ import annotations

ANSWERS = {"tilt": 1.5, "puff": 1.2, "runes": 1.4}      # Echo's to a click, in seconds
VANISH = 0.225              # three pictures of the glitch
UNSEEN, FAINT = 0.5, 0.15   # how much of Shade shows in an anonymous session, and in the shadows
REMEMBER = 60.0             # an alert that came at a bad moment is acted on this much later at most


class Cloaked:
    def _init_cloaked(self) -> None:
        self._alarm = -999.0        # when Maze Guard last raised one that is not dealt with
        self._told = -999.0
        self._shadow_at = 0.0
        self._answer = ""

    # ── what they look like ───────────────────────────────────────────────

    @property
    def guise(self) -> str:
        """Which other set of pictures to use, "" for the usual one."""
        if self.cross:
            return "angry"
        if self.character == "shade" and (self.world.private or self.act == "fade"):
            return "veiled"
        if self.character == "echo" and (self.world.thinking or self.act == "guard"):
            return "lit"
        return ""

    @property
    def opacity(self) -> float:
        o = UNSEEN if self.character == "shade" and self.world.private else 1.0
        if self.act == "fade":
            k = max(0.0, min(1.0, self.t / 1.2, (self.dur - self.t) / 0.8))
            o -= (o - FAINT) * k
        if self.character == "shade":
            o *= self._own_opacity()
        return round(o, 2)

    def _leave_shadow(self) -> None:
        if self.character == "shade" and self.act in ("walk", "tosnack", "stalk") and self.clock >= self._shadow_at:
            self._shadow_at = self.clock + 0.2
            self._shadow()

    def _shadow(self) -> None:
        self.fx.append(("shadow", self.x, self.y - self.height / 2))

    # ── by themselves ─────────────────────────────────────────────────────

    def _cloaked_options(self) -> dict[str, float]:
        if self.character == "shade":
            return {"fade": 1.8, "slip": 1.4 if self.world.above and self.world.windows else 0.0}
        if self.character == "echo":
            return {"sentry": 4.0 if self._on_window() else 1.4, "mark": 1.6 if self._on_window() else 0.0}
        return {}

    def _do_cloaked(self, pick: str) -> None:
        rng = self.rng
        if pick == "fade":
            self.start("fade", rng.uniform(4, 8), "idle")
        elif pick == "slip":                # out here, in somewhere else
            self.start("vanish", VANISH, "glitch")
        elif pick == "mark":                # seals the edge of the window it stands on
            self.start("mark", 3.2, "show")
        elif pick == "sentry":
            self.start("sentry", rng.uniform(8, 18))

    def _look_around(self, seconds: float) -> None:
        self._turn_at = self.clock + 1.6
        self.start("scout", seconds, "idle")

    def _keep_watch(self) -> None:
        if self.act == "scout" and self.clock >= self._turn_at:
            self.facing = -self.facing
            self._turn_at = self.clock + self.rng.uniform(1.4, 2.6)
        elif self.act in ("sentry", "vigil"):
            cur = self.world.cursor
            if cur and self._on_screen(cur) and abs(cur[0] - self.x) > self.half:
                self.facing = 1 if cur[0] > self.x else -1

    def _sentry_frame(self) -> int:
        """Straight ahead, to the side, or down at the cursor; or a blink."""
        cur = self.world.cursor
        if self.anim_t % 4.3 > 4.1:
            return 3
        if not cur or not self._on_screen(cur) or abs(cur[0] - self.x) <= self.half * 2:
            return 0
        return 2 if cur[1] > self.y else 1

    # ── an alert ──────────────────────────────────────────────────────────

    def alert(self) -> None:
        if self.character != "echo":
            return
        self._alarm = self.clock
        if self.act == "guard":
            self.t = min(self.t, 1.0)       # stays on its guard while they keep coming
            self._alarm = -999.0
        elif self._free() and not self.paused:
            self._on_guard()

    def _alarmed(self) -> bool:
        return self.character == "echo" and self.clock - self._alarm < REMEMBER

    def _on_guard(self) -> None:
        self._alarm = -999.0
        self._emit("bang", 0, 2)
        if self.clock - self._told > 30:
            self._told = self.clock
            self.say.append(("pet_say_guard", {}))
        self.start("guard", 6.0, then="look")

    # ── a click ───────────────────────────────────────────────────────────

    def _answer_click(self) -> bool:
        if self.character == "shade":
            self._shadow()
            self.start("vanish", VANISH, "glitch")
            return True
        if self.character == "echo":
            self._answer = self.rng.choice([a for a in ANSWERS if a != self._answer])
            if self._answer == "runes":
                self._runes()
            else:
                self.start(self._answer, ANSWERS[self._answer])
            return True
        return False

    def _runes(self) -> None:
        self.start("runes", ANSWERS["runes"], "happy")
        for i, dx in enumerate((-13, -5, 5, 13)):
            self._emit(f"rune{(i + self.rng.randrange(3)) % 3}", dx, 4 - 4 * (i in (1, 2)))

    def _reappear(self) -> None:
        """At an end of some other piece of ground, well away from here."""
        floors = self.segments()
        docks = [s for s in floors if s.dock]
        spots = []
        for s in floors:
            for a, b in self.open_floor(s):
                spots += [(x, s) for x in (a, b) if s.id or not any(d.x0 <= x <= d.x1 for d in docks)]

        def far(spot) -> float:
            return abs(spot[0] - self.x) + abs(spot[1].y - self.y)
        if spots:
            away = [s for s in spots if far(s) > self.world.w * 0.35] or [max(spots, key=far)]
            self.x, seg = self.rng.choice(away)
            self.y = seg.y
            self._attach(seg)
            self.facing = 1 if self.x < self.world.w / 2 else -1
        self.start("appear", VANISH, "unglitch", then="look")
