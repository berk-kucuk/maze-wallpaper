"""What the pet does with its time: small scenes from the life of somebody with
a computer and a labyrinth. A part of brain.Pet.

They are drawn from a shuffled bag, so that every one of them comes round before
any comes twice. scene() says which props to draw, and where.
"""
from __future__ import annotations

import math

from mazewallpaper.pet.stern import AT_UPDATES, OWN, SMOOTH

# name: (seconds, animation, needs the floor or a panel, room in front in pixels of the drawing)
HOBBIES = {
    "laptop": ((9, 20), "lap", False, 0), "read": ((9, 22), "hold", False, 0),
    "coffee": ((7, 16), "hold", False, 0), "guitar": ((7, 17), "strum", False, 0),
    "duck": ((9, 9), "lap", False, 36), "robot": ((9, 9), "sit", False, 36),
    "terminal": ((9.5, 9.5), "type", True, 42), "install": ((7.5, 7.5), "build", True, 42),
    "vault": ((7, 7), "build", True, 40), "repair": ((8, 8), "build", True, 36),
    "map": ((9, 9), "build", True, 42), "bug": ((12, 12), "surprise", True, 110),
    "plane": ((0.7, 0.7), "fish", True, 120),
}
# With what only one of the grave ones does.
SCENES = HOBBIES | {k: v for own in OWN.values() for k, v in own.items()}
BUSY = ("bug", "vault", *SMOOTH)                 # need every frame
SEAT = {"laptop": 8, "duck": 8, "read": 8, "guitar": 8}     # done on a pouffe, this high
SHORT = {"robot": 5, "penguin": 4}      # and this much higher for them
QUIET = {0: 1.5, 1: 1.0, 2: 0.45}      # by temperament: the pause between two scenes
LINES, PATH = 6, 6                      # pictures of the terminal and of the map


class Hobbies:
    def _init_hobbies(self) -> None:
        self.updating = False       # packages are being installed right now
        self.low_battery = False
        self._hobby_at = 0.0        # not before this
        self._bag: list[str] = []
        self._hb: dict = {}

    # ── choosing ──────────────────────────────────────────────────────────

    def _room(self, way: int) -> float:
        """Free ground on one side of the pet."""
        for a, b in self.open_floor():
            if a - 2 <= self.x <= b + 2:
                return b - self.x if way > 0 else self.x - a
        return 0.0

    def _can(self, name: str) -> bool:
        g = self.ground
        if g is None:
            return False
        _, _, floor, room = SCENES[name]
        if floor and g.id and not g.dock:
            return False
        return max(self._room(1), self._room(-1)) >= room * self.scale

    def _next_hobby(self) -> str | None:
        for _ in range(2):
            for name in self._bag:
                if self._can(name):
                    self._bag.remove(name)
                    return name
            # All that are left cannot be done here. Begin again with the rest.
            fresh = [n for n in OWN.get(self.character, HOBBIES) if n not in self._bag]
            self.rng.shuffle(fresh)
            self._bag = fresh + self._bag
        return None

    def begin(self, name: str) -> None:
        S, rng = self.scale, self.rng
        (lo, hi), anim, _, room = SCENES[name]
        if room and self._room(self.facing) < room * S:
            self.facing = -self.facing
        f = self.facing
        self._hb = {"f": f, "pause": rng.uniform(0, 3)}
        self.start(name, rng.uniform(lo, hi), anim)
        # Then nothing special for a while, sometimes a short one.
        self._hobby_at = self.clock + self.dur + rng.triangular(12, 110, 35) * QUIET.get(self.world.activity, 1.0)
        if name == "bug":
            self._hb["bug"] = self.x + f * 34 * S
            self._hb["end"] = self.x + f * min(self._room(f), rng.uniform(150, 330) * S)
            self._emit("bang", 0, 2)
        elif name == "terminal":
            self._hb["fails"] = rng.random() < 0.4

    def do_something(self) -> None:
        """Asked for by the user: the next scene, at once."""
        if self.act in ("held", "air") or self.game or self.ground is None:
            return
        name = self._next_hobby()
        if name:
            self.begin(name)

    def news(self) -> bool:
        """Something going on in the system it takes part in."""
        if self._alarmed():
            self._on_guard()
            return True
        if self.stern and self.updating != self._saw_update:
            self._saw_update = self.updating
            scene = AT_UPDATES.get(self.character)
            if self.updating and scene and self._can(scene):
                self.begin(scene)
                return True
        if self.updating and not self.stern and self._can("install") and not self._hb.get("done"):
            self.begin("install")
            self._hb["real"], self.dur = True, 1800.0
            return True
        if not self.updating:
            self._hb.pop("done", None)
        if self.low_battery and self.rng.random() < 0.5:
            self.start("tired", self.rng.uniform(8, 14), "sleep")
            return True
        return False

    # ── doing ─────────────────────────────────────────────────────────────

    def presence(self) -> float:
        """0 to 1: the things of a scene come and go softly."""
        if self.act not in SCENES:
            return 1.0
        k = min(1.0, self.t / 0.35, max(0.0, self.dur - self.t) / 0.35)
        return k * k * (3 - 2 * k)

    @property
    def seat(self) -> float:
        """How high it sits, in pixels of the drawing."""
        return (SEAT[self.act] + self._low) * self.presence() if self.act in SEAT else 0.0

    @property
    def _low(self) -> int:
        """The short ones sit on two pouffes, to look over the laptop."""
        return SHORT.get(self.character, 0)

    def _hobby_step(self, dt: float) -> None:
        a, t, S, hb = self.act, self.t, self.scale, self._hb
        f = hb.get("f", self.facing)
        self._own_step(dt)
        if a == "guitar" and self._every(0.65):
            self._emit("note", self.rng.choice((-14, 14)), 6)
        elif a == "laptop":
            self.play("lap" if (t + hb["pause"]) % 5.5 < 3.9 else "ponder")
        elif a == "terminal":
            stuck = hb["fails"] and 3.6 < t < 5.2
            self.play("surprise" if stuck else "type" if t < 8.4 else "happy")
        elif a == "duck":
            self.play("lap" if t < 2.2 or 5.8 < t < 8 else "joy" if 4.8 < t <= 5.8 else "joy" if t >= 8 else "ponder")
        elif a == "robot":
            self.play("happy" if t > 7.6 else "sit")
        elif a == "install":
            if hb.get("real"):
                if not self.updating and t > 2.5:      # finished
                    hb["real"] = False
                    self.t, self.dur = 6.1, 7.5
            elif t > 6:
                self.play("happy")
        elif a == "vault":
            self.play("happy" if t > 5.6 else "build")
        elif a == "repair":
            self.play("happy" if t > 6.4 else "build")
            if t < 5.6 and self._every(0.45):
                self.fx.append(("spark", self.x + f * (17 + self.rng.uniform(-3, 5)) * S, self.y - self.rng.uniform(6, 14) * S))
        elif a == "map" and t > 7.6:
            self.play("happy")
        elif a == "bug" and t > 0.8:
            self.play("run")
            left = (hb["end"] - hb["bug"]) * f
            if left > 0:
                hb["bug"] += f * min(left, (62 + 26 * math.sin(t * 5)) * S * dt)
            self._go(hb["bug"], 66 * S, dt)
            if self.act == "bug" and abs(hb["bug"] - self.x) < 9 * S:
                self._dust()
                hb["find"] = "jar"
                self.start("show", 2.2, then="cheer")

    def _dust(self) -> None:
        for d in (-0.8, 0.8):
            self.fx.append(("dust", self.x + d * self.half, self.y - 4))

    def _hobby_done(self, a: str) -> None:
        f = self._hb.get("f", self.facing)
        if a == "plane":
            return self._throw_plane(f)
        if a == "install":
            self._hb["done"] = self.updating
        return self.start("idle", self.rng.uniform(0.6, 1.4))

    # ── what to draw ──────────────────────────────────────────────────────

    def scene(self) -> list[tuple[str, float, float, bool, bool]]:
        """(prop, x, its lowest point, in front of the pet, mirrored)"""
        S, t, a, hb = self.scale, self.t, self.act, self._hb
        x, y, f = self.x, self.y, hb.get("f", self.facing)
        out = []

        def put(name: str, dx: float, up: float, front: bool = True, flip: bool = False) -> None:
            out.append((name, x + f * dx * S, y - up * S, front, flip))
        box = self.box()
        if box:
            bx, by = self.hide["box"]
            out.append(("box", bx, by, True, False))
        self._own_scene(put)
        out += self._trial_scene()
        if a in SEAT:
            put("pouffe", 0, 0, front=False)
            if self._low:
                put("pouffe", 0, self._low, front=False)
        if a == "read":
            put("book1" if t % 3.4 > 3.1 else "book0", 0, 7 + 0.6 * self._low)
        elif a == "laptop":
            put("laptop", 0, 1)
        elif a == "coffee":
            sip = t % 3.4 > 2.5
            if self.character == "robot":            # drinks something else
                put("oil", 14 if sip else 16, 8 if sip else 3, flip=f > 0)
            elif self.character == "penguin":
                put("cup", 4 if sip else 15, 7 if sip else 5, flip=f < 0)
            else:
                put("cup", 3 if sip else 12, 3 if sip else 4, flip=f < 0)
        elif a == "guitar":
            put("guitar", 1, 7 + 0.6 * self._low, flip=f < 0)
        elif a == "plane":
            put("plane0", 13, 14, flip=f < 0)
        elif a == "terminal":
            stuck = hb["fails"] and 3.6 < t < 5.2
            n = min(LINES - 1, int(t / 8.4 * LINES))
            put("termx" if stuck else "termok" if t >= 8.4 else f"term{n}", 27, 0, front=False)
            put("keyboard", 0, 0)
        elif a == "duck":
            put("laptop", 0, 1)
            put("duck", 25, 0, flip=f > 0)
            if 2.4 < t < 3.4:
                put("what", 0, 38)
            elif 3.6 < t < 4.7:
                put("talk", 25, 13)
            elif 4.8 < t < 5.8:
                put("bulb", 0, 41)
        elif a == "robot":
            put(f"robot{int(t * 2) % 2}", 26, 0, front=False)
            if t < 7.6:
                turn = int(t / 1.25) % 3
                put(("what", "talk", "code")[turn], 0 if turn == 0 else 26, 34 if turn == 0 else 21)
            else:
                put("bulb", 26, 21)
        elif a == "install":
            put("pkg0" if t < 1.4 else "pkg1", 26, 0, front=False)
            if hb.get("real"):
                n = 1 + int((t - 1.4) * 2) % 8 if t > 1.4 else 0
            else:
                n = min(8, max(0, int((t - 1.4) / 4.4 * 8) + 1))
            if t > 6 and not hb.get("real"):
                put("check", 26, 26)
            elif t > 1.4:
                put(f"load{n}", 26, 26)
        elif a == "vault":
            if t < 2:
                put(f"safe{int(t * 4) % 2}", 26, 0, front=False)
            elif t < 4.6:
                put("safe2", 26, 0, front=False)
                k = min(1.0, max(0.0, (t - 2.5) / 1.2))
                put("key", 11 + 13 * k, 9 + 14 * k * (1 - k) - 2 * k)
            else:
                put("safe0", 26, 0, front=False)
                put("lock", 26, 24)
        elif a == "repair":
            put("pc1" if t > 5.6 else "pc0", 23, 0, front=False)
            if t < 5.6:
                put("driver", 13 + int(t * 5) % 2, 8, flip=f < 0)
        elif a == "map":
            put(f"map{min(PATH - 1, int(t / 7.6 * PATH))}", 28, 0, front=False)
        elif a == "bug":
            out.append((f"bug{int(t * 10) % 2 if t > 0.8 else 0}", hb["bug"], y, True, f < 0))
        elif a == "show" and hb.get("find"):
            put(hb["find"], 0, {"robot": 25, "penguin": 28}.get(self.character, 33))
        elif a == "holo":
            put(f"holo{min(3, int(t / 0.45)) if t % 1.7 > 0.12 else 4}", 0, 27)
        elif a == "tired":
            put(f"battery{int(t * 1.5) % 2}", 0, 32 if self.stern else 27)
        return out
