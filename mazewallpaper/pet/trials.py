"""What the grave ones have instead of games: a trial each, asked for from the
menu. The Minotaur's duel: get the cursor out of the way of his charges.
Shade's hunt: click it before it is gone again. Echo's stones: repeat the order
in which they lit up.

A part of brain.Pet; while one runs, `game` is "trial".
"""
from __future__ import annotations

CHARGES, POPS, STONES = 8, 10, 9        # how much of it makes a win
GOOD_HUNT = 7                           # caught out of ten
PATIENCE = 10.0                         # without the user: it calls it off


class Trials:
    def _init_trials(self) -> None:
        self.trial: dict = {}

    def start_trial(self) -> None:
        if not self.stern or self.game or self.act in ("held", "air", "climb") or self.ground is None:
            return
        self._wake_game("trial")
        self.anger, self._owed, self._looming = 0.0, False, False
        self.trial = {"n": 0, "won": 0, "left": 0.0, "order": [], "phase": "", "lit": None}
        self.say.append((f"pet_say_trial_{self.character}", {}))
        self._face_cursor()
        # The stones appear where the bubble is, so that has to go first.
        self.start("brace", 3.4 if self.character == "echo" else 1.8, "glare" if self.character == "minotaur" else "idle")

    def _trial_next(self) -> None:
        if self.character == "minotaur":
            self._duel_next()
        elif self.character == "shade":
            self._hunt_next()
        else:
            self._stones_next()

    def _trial_over(self, won: bool, score: int) -> None:
        kind = self.character
        best = score > self.records.get(f"trial_{kind}", 0)
        if best:
            self.records[f"trial_{kind}"] = score
        self.game = None
        self.say.append((f"pet_say_trial_{kind}_{'won' if won else 'best' if best else 'lost'}", {"n": score}))
        if won:
            self.start("happy", 1.6)
        elif kind == "minotaur":
            self._wrath()
        else:
            self.start("idle", 2.0)

    def _trial_left(self) -> None:
        self.game = None
        self.say.append(("pet_say_trial_left", {}))
        self.start("back", 2.5)

    def _trial_poke(self) -> None:
        """Clicked during the trial. Only Shade's is about that."""
        if self.character == "shade" and self.act in ("bait", "appear"):
            self.trial["won"] += 1
            self._emit("bang", 0, 2)
            self.start("vanish", 0.225, "glitch")

    # ── the duel ──────────────────────────────────────────────────────────

    def _duel_next(self) -> None:
        tr, cur, S = self.trial, self.world.cursor, self.scale
        if tr["phase"] == "rush":            # past you
            tr["n"] += 1
            tr["phase"] = ""
            if tr["n"] >= CHARGES:
                return self._trial_over(True, tr["n"])
        ready = cur is not None and self._on_screen(cur) and self.y - self.height * 1.1 <= cur[1] <= self.y + 4
        if tr["phase"] == "paw" and ready:
            tr["phase"], tr["left"] = "rush", 0.0
            g = self.ground
            self._face_cursor()
            a, b = max(g.x0, self.half), min(g.x1, self.world.w - self.half)
            tr["to"] = min(max(cur[0] + self.facing * 45 * S, a), b)
            return self.start("rush", 3.0, "charge")
        if not ready:                        # it has to be on his level
            tr["left"] += 0.6
            if tr["left"] > PATIENCE:
                return self._trial_left()
        tr["phase"] = "paw"
        self._face_cursor()
        self.start("paw", max(0.4, 1.0 - 0.08 * tr["n"]), "charge")

    def _rush(self, dt: float) -> None:
        cur, S = self.world.cursor, self.scale
        there = self._go(self.trial["to"], (135 + 13 * self.trial["n"]) * S, dt)
        if self.act != "rush":
            return
        if cur and abs(cur[0] - self.x) < 11 * S and self.y - self.height <= cur[1] <= self.y + 4:
            return self._trial_over(False, self.trial["n"])
        if self._every(0.1):
            self.fx.append(("dust", self.x - self.facing * self.half, self.y - 4))
        if there:
            self.t = self.dur + 1

    # ── the hunt ──────────────────────────────────────────────────────────

    def _hunt_next(self) -> None:
        if self.trial["n"] >= POPS:
            return self._trial_over(self.trial["won"] >= GOOD_HUNT, self.trial["won"])
        self.start("vanish", 0.225, "glitch")

    def _pop_up(self) -> None:
        tr, rng = self.trial, self.rng
        if tr["n"] >= POPS:
            return self._hunt_next()
        spots = [(rng.uniform(a, b), s) for s in self.segments() for a, b in self.open_floor(s)]
        far = [s for s in spots if abs(s[0] - self.x) + abs(s[1].y - self.y) > 90 * self.scale]
        if spots:
            self.x, seg = rng.choice(far or spots)
            self.y = seg.y
            self._attach(seg)
        tr["n"] += 1
        self._face_cursor()
        self.start("appear", 0.225, "unglitch", then="bait")

    # ── the stones ────────────────────────────────────────────────────────

    def stones(self) -> list[tuple[float, float]]:
        """Where the three stand: the middle of the lower edge of each."""
        if self.game != "trial" or self.character != "echo" or self.act != "rite":
            return []
        S = self.scale
        x = min(max(self.x, 30 * S), self.world.w - 30 * S)
        y = max(self.y - 40 * S, 21 * S)
        return [(x + dx * S, y - (4 * S if dx == 0 else 0)) for dx in (-20, 0, 20)]

    def stone_boxes(self) -> list[tuple[float, float, float, float]]:
        S = self.scale
        return [(x - 8 * S, y - 16 * S, 16 * S, 18 * S) for x, y in self.stones()]

    def _stones_next(self) -> None:
        self._show_order()
        self.start("rite", 9999, "sentry")

    def _show_order(self) -> None:
        tr = self.trial
        tr["order"].append(self.rng.randrange(3))
        tr.update(phase="show", since=self.clock + 0.7, step=0, lit=None)

    def _press_stone(self, x: float, y: float) -> bool:
        tr = self.trial
        for i, (bx, by, w, h) in enumerate(self.stone_boxes()):
            if bx <= x <= bx + w and by <= y <= by + h:
                if tr["phase"] == "answer":
                    right = tr["order"][tr["step"]] == i
                    tr["lit"], tr["off"] = i, self.clock + 0.3
                    tr["left"] = 0.0
                    if not right:
                        tr.update(phase="wrong", off=self.clock + 1.2)
                    else:
                        tr["step"] += 1
                        if tr["step"] == len(tr["order"]):
                            tr["phase"] = "right"
                            tr["off"] = self.clock + 0.4
                return True
        return False

    def _rite(self, dt: float) -> None:
        tr = self.trial
        phase, now = tr["phase"], self.clock
        if phase == "show":
            beat = max(0.36, 0.62 - 0.03 * len(tr["order"]))
            i = int((now - tr["since"]) / beat) if now >= tr["since"] else -1
            if i >= len(tr["order"]):
                tr.update(phase="answer", step=0, lit=None, left=0.0, off=0.0)
            else:
                dark = i < 0 or (now - tr["since"]) % beat > beat * 0.7
                tr["lit"] = None if dark else tr["order"][i]
        elif phase == "answer":
            tr["left"] += dt
            if now >= tr["off"]:
                tr["lit"] = None
            if tr["left"] > PATIENCE:
                self._trial_left()
        elif now >= tr["off"]:
            done = len(tr["order"])
            if phase == "wrong":
                self._trial_over(False, done - 1)
            elif done >= STONES:
                self._trial_over(True, done)
            else:
                self._show_order()

    def _trial_scene(self) -> list[tuple[str, float, float, bool, bool]]:
        tr = self.trial
        return [((f"wrong{i}" if tr["phase"] == "wrong" else f"lit{i}") if tr["lit"] == i else f"stone{i}", x, y, True, False)
                for i, (x, y) in enumerate(self.stones())]
