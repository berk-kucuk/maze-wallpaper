"""The process behind the desktop pet: `maze-wallpaper --pet-run`.

One see-through window covers the pet's screen as a Wayland layer surface:
over the windows, or between them and the desktop. Clicks go through it
everywhere except on the pet and its toys. Running outside plasmashell means a
bug here can take down the pet, never the desktop.

It exits when the pet is switched off, so a disabled pet costs nothing.
"""
from __future__ import annotations

import json
import os
import re
import signal
import sys
import time
from pathlib import Path

# The pet is a few small pictures. Drawn on the CPU it needs no GL context, and
# only the pixels that changed are handed to the compositor.
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from PyQt6 import sip  # noqa: E402
from PyQt6.QtCore import (  # noqa: E402
    QFileSystemWatcher, QObject, QProcess, QSize, Qt, QTimer, QUrl, pyqtClassInfo,
    pyqtProperty, pyqtSignal, pyqtSlot,
)
from PyQt6.QtDBus import QDBusConnection, QDBusInterface  # noqa: E402
from PyQt6.QtGui import QGuiApplication, QImage, QRegion  # noqa: E402
from PyQt6.QtNetwork import QLocalServer, QLocalSocket  # noqa: E402
from PyQt6.QtQml import QQmlApplicationEngine  # noqa: E402
from PyQt6.QtQuick import QQuickImageProvider  # noqa: E402

from mazewallpaper.core import media, paths, settings  # noqa: E402
from mazewallpaper.gui.i18n import t as _t  # noqa: E402
from mazewallpaper.pet.brain import MOVING, Pet, Win, World  # noqa: E402
from mazewallpaper.pet.signals import Effort, GuardAlerts, Privacy  # noqa: E402

# In the user's own runtime directory: a bare name would land in /tmp, where
# one user's pet would keep everyone else's from starting.
SINGLETON = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}", "maze-wallpaper-pet")
SERVICE = "com.mazelinux.WallpaperPet"
SCRIPT = "maze-wallpaper-pet"
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data" / "pets"
_MAIN_PY = HERE.parent.parent / "main.py"
_MUSIC_MS = 2500
PACMAN_LOCK = Path("/var/lib/pacman/db.lck")     # there while pacman works
LOW_BATTERY = 15


def already_running() -> bool:
    sock = QLocalSocket()
    sock.connectToServer(SINGLETON)
    running = sock.waitForConnected(200)
    sock.disconnectFromServer()
    return running


class Sprites(QQuickImageProvider):
    """image://pet/<character or guise>/<animation>/<frame>/<scale> and
    image://pet/prop/<name>/0/<scale>, enlarged without smoothing."""

    def __init__(self, manifest: dict):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self.manifest = manifest
        self.sheets = {n: QImage(str(DATA / f"{n}.png")) for n in [*manifest["pets"], *manifest["guises"], "props"]}
        self._cache: dict[str, QImage] = {}

    def requestImage(self, key: str, _size: QSize):
        img = self._cache.get(key)
        if img is None:
            img = self._cache[key] = self._make(key)
        return img, img.size()

    def _make(self, key: str) -> QImage:
        blank = QImage(1, 1, QImage.Format.Format_ARGB32_Premultiplied)
        blank.fill(0)
        try:
            who, name, frame, scale = key.split("/")
            if who == "prop":
                x, y, w, h = self.manifest["props"][name]
                part = self.sheets["props"].copy(x, y, w, h)
            else:
                w, h = self.manifest["cell"]
                d = self.manifest["dense"]
                part = self.sheets[who].copy(int(frame) * w * d, self.manifest["animations"][name]["row"] * h * d, w * d, h * d)
            s = max(1, int(scale))
            return part.scaled(w * s, h * s, transformMode=Qt.TransformationMode.FastTransformation) \
                .convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        except (KeyError, ValueError):
            return blank


@pyqtClassInfo("D-Bus Interface", SERVICE)
class Senses(QObject):
    """Where the KWin script reports to."""
    cursor_at = pyqtSignal(float, float)
    windows_at = pyqtSignal(list)
    _shaking = False

    @pyqtSlot(str)
    def cursor(self, text: str) -> None:
        try:
            x, y = map(float, text.split(","))
        except ValueError:
            return
        self.cursor_at.emit(x, y)

    @pyqtSlot(str)
    def windows(self, text: str) -> None:
        try:
            rows = [(str(r[0]), *map(float, r[1:5]), bool(r[5]), bool(r[6]), bool(r[7])) for r in json.loads(text)]
        except (ValueError, TypeError, IndexError):
            return
        self.windows_at.emit(rows)

    def load(self) -> bool:
        bus = QDBusConnection.sessionBus()
        if not (bus.registerService(SERVICE)
                and bus.registerObject("/Pet", self, QDBusConnection.RegisterOption.ExportAllSlots)):
            return False
        kwin = QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", bus)
        kwin.call("unloadScript", SCRIPT)         # left over from a crash
        reply = kwin.call("loadScript", str(HERE / "sense.js"), SCRIPT).arguments()
        if not reply or not isinstance(reply[0], int) or reply[0] < 0:
            return False
        QDBusInterface("org.kde.KWin", f"/Scripting/Script{reply[0]}", "org.kde.kwin.Script", bus).call("run")
        return True

    def shake(self, wid: str, dx: int, dy: int) -> None:
        """Let KWin shake a window; see shake.js."""
        if self._shaking or not re.fullmatch(r"\{[0-9a-f-]{36}\}", wid):
            return
        code = (HERE / "shake.js").read_text(encoding="utf-8")
        for name, value in (("@ID@", wid), ("@DX@", str(int(dx))), ("@DY@", str(int(dy)))):
            code = code.replace(name, value)
        f = Path(SINGLETON + "-shake.js")          # the user's own runtime directory
        f.write_text(code, encoding="utf-8")
        bus = QDBusConnection.sessionBus()
        kwin = QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting", bus)
        reply = kwin.call("loadScript", str(f), SCRIPT + "-shake").arguments()
        if not reply or not isinstance(reply[0], int) or reply[0] < 0:
            return
        self._shaking = True
        QDBusInterface("org.kde.KWin", f"/Scripting/Script{reply[0]}", "org.kde.kwin.Script", bus).call("run")
        QTimer.singleShot(1000, self._shaken)

    def _shaken(self) -> None:
        if self._shaking:
            self._shaking = False
            QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                           QDBusConnection.sessionBus()).call("unloadScript", SCRIPT + "-shake")
            Path(SINGLETON + "-shake.js").unlink(missing_ok=True)

    def unload(self) -> None:
        QDBusInterface("org.kde.KWin", "/Scripting", "org.kde.kwin.Scripting",
                       QDBusConnection.sessionBus()).call("unloadScript", SCRIPT)


def battery_low(root: Path = Path("/sys/class/power_supply")) -> bool:
    """A laptop's battery is nearly empty and not charging."""
    try:
        for bat in root.glob("BAT*"):
            if (bat / "status").read_text().strip() == "Discharging" \
                    and int((bat / "capacity").read_text()) <= LOW_BATTERY:
                return True
    except (OSError, ValueError):
        pass
    return False


def on_screen(rows: list, x: float, y: float, w: float, h: float) -> list[Win]:
    """The rows that touch a screen, topmost first, in its own coordinates."""
    out: list[Win] = []
    covered = False                 # an ordinary window lies above
    for wid, wx, wy, ww, wh, dock, full, active in reversed(rows):
        if wx + ww <= x or wx >= x + w or wy + wh <= y or wy >= y + h:
            continue
        # A fullscreen window with others on top of it hides nothing.
        out.append(Win(wid, wx - x, wy - y, ww, wh, dock, full and not covered, active))
        covered = covered or not dock
    return out


class Records:
    def __init__(self):
        try:
            data = json.loads(paths.PET_FILE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        data = data if isinstance(data, dict) else {}
        self.best = {k: float(v) for k, v in (data.get("best") or {}).items() if isinstance(v, (int, float))}

    def save(self) -> None:
        try:
            paths.PET_FILE.parent.mkdir(parents=True, exist_ok=True)
            tmp = paths.PET_FILE.with_suffix(".tmp")
            tmp.write_text(json.dumps({"best": self.best}, indent=1), encoding="utf-8")
            tmp.replace(paths.PET_FILE)
        except OSError as e:
            print(f"maze-wallpaper-pet: records not saved: {e}", file=sys.stderr)


class PetApp(QObject):
    """The bridge between brain.Pet and pet.qml."""
    changed = pyqtSignal()
    configured = pyqtSignal()
    menu_changed = pyqtSignal()
    bubble_changed = pyqtSignal()
    effect = pyqtSignal(str, float, float)

    def __init__(self, app: QGuiApplication):
        super().__init__()
        self._app = app
        self.manifest = json.loads((DATA / "pets.json").read_text(encoding="utf-8"))
        self.records = Records()
        full = settings.load()
        self.cfg, self.language = full.pet, full.language
        self.world = World()
        self._rows: list = []
        self._menu = False
        self._bubble = ""
        self._state: tuple = ()
        self._shown = True
        self.privacy, self.effort, self.guard = Privacy(), Effort(), GuardAlerts()
        self.pet = Pet(self.cfg.character, self.cfg.size, self.world)
        self.pet.records.update({k: v for k, v in self.records.best.items() if k in ("tag", "hide_time")})

        self.engine = QQmlApplicationEngine()
        self.engine.warnings.connect(lambda ws: [print("maze-wallpaper-pet:", w.toString(), file=sys.stderr) for w in ws])
        self.engine.addImageProvider("pet", Sprites(self.manifest))
        self.engine.rootContext().setContextProperty("pet", self)
        self.window = None

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)
        self._last = time.monotonic()
        self._bubble_timer = QTimer(self)
        self._bubble_timer.setSingleShot(True)
        self._bubble_timer.timeout.connect(lambda: self._set_bubble(""))
        self._music = QTimer(self)
        self._music.timeout.connect(self._check_music)
        self._music.timeout.connect(self._check_system)
        self._music.start(_MUSIC_MS)

        self.senses = Senses()
        self.senses.cursor_at.connect(self._on_cursor)
        self.senses.windows_at.connect(self._on_windows)

        paths.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        self._watch = QFileSystemWatcher([str(paths.CONFIG_DIR)], self)
        self._watch.directoryChanged.connect(lambda _p: self._reload())
        app.screenRemoved.connect(lambda _s: QTimer.singleShot(300, self._place))
        app.screenAdded.connect(lambda _s: QTimer.singleShot(300, self._place))
        app.primaryScreenChanged.connect(lambda _s: QTimer.singleShot(300, self._place))

    # ── start and stop ────────────────────────────────────────────────────

    def begin(self) -> bool:
        self.engine.load(QUrl.fromLocalFile(str(HERE / "pet.qml")))
        if not self.engine.rootObjects():
            return False
        self.window = self.engine.rootObjects()[0]
        self.window.widthChanged.connect(self._resized)
        self.window.heightChanged.connect(self._resized)
        self.window.screenChanged.connect(lambda _s: self._resized())
        self._place()
        if not self.senses.load():
            print("maze-wallpaper-pet: KWin scripting is not available; the pet cannot see "
                  "windows or the cursor", file=sys.stderr)
        self._tick()
        return True

    def end(self) -> None:
        self._timer.stop()
        self.senses._shaken()
        self.senses.unload()
        # Before this object goes, or every binding complains on the way out.
        self.window = None
        sip.delete(self.engine)

    def _screen(self):
        screens = self._app.screens()
        return next((s for s in screens if s.name() == self.cfg.screen), None) or self._app.primaryScreen()

    def _place(self) -> None:
        """(Re)open the window on the pet's screen."""
        screen = self._screen()
        if screen is None or self.window is None:
            return
        g = screen.geometry()
        if self.window.isVisible() and self.window.screen().name() == screen.name() \
                and (self.world.w, self.world.h) == (g.width(), g.height()):
            return
        self.window.setVisible(False)
        self.window.setProperty("target", screen)
        self.window.setScreen(screen)
        self.window.setGeometry(g)
        self.world.w, self.world.h = g.width(), g.height()
        self._mask(force=True)
        self.window.setVisible(True)
        self.pet.x = min(max(self.pet.x, 100), g.width() - 100)
        self.pet.y = max(0.0, g.height() - 600.0)      # drops in, softly enough to land well
        self.pet.ground = None
        self.pet.start("air", anim="fall")
        self._apply_windows()

    def _resized(self) -> None:
        """The world is the window as it really is. Whatever screen the
        compositor gave it, the pet must walk on that one's bottom edge."""
        if not self.window.isVisible():
            return
        w, h = self.window.width(), self.window.height()
        if w < 200 or h < 200 or (self.world.w, self.world.h) == (w, h):
            return
        self.world.w, self.world.h = w, h
        self.pet.x = min(max(self.pet.x, self.pet.half), w - self.pet.half)
        self._apply_windows()
        self._soon()

    def _reload(self) -> None:
        full = settings.load()
        old, new = self.cfg, full.pet
        if full.language != self.language:
            self.language = full.language
            self.configured.emit()
        if new == old:
            return
        self.cfg = new
        if not new.enabled:
            self._app.quit()
            return
        self.pet.character, self.pet.scale = new.character, new.size
        if new.character != old.character:
            self.effect.emit("dust", self.pet.x, self.pet.y - self.pet.height / 2)
            if self.pet._free():
                self.pet.start("happy", 1.2)
        self.world.activity = new.activity
        if new.screen != old.screen:
            self._place()
        elif new.above != old.above:
            # Behind a window the compositor asks for no frames, and without a
            # frame the new layer never arrives. A new surface always does.
            self.window.setVisible(False)
            self.window.setVisible(True)
            if self.pet.act == "sleep":
                self.pet.start("stretch", 0.8)
        self._apply_windows()
        self.configured.emit()
        self._soon()

    # ── senses ────────────────────────────────────────────────────────────

    def _origin(self) -> tuple[float, float]:
        s = self.window.screen() if self.window is not None and self.window.isVisible() else self._screen()
        g = s.geometry() if s else None
        return (g.x(), g.y()) if g else (0, 0)

    def _on_cursor(self, x: float, y: float) -> None:
        ox, oy = self._origin()
        self.pet.cursor(x - ox, y - oy)

    def _on_windows(self, rows: list) -> None:
        self._rows = rows
        self._apply_windows()
        self._soon()

    def _apply_windows(self) -> None:
        self.world.above = self.cfg.above or self.pet.game == "hide"
        self.world.activity = self.cfg.activity
        self.world.windows = on_screen(self._rows, *self._origin(), self.world.w, self.world.h)

    def _check_music(self) -> None:
        if not self.pet.paused:
            self.world.music = any(p.status == "Playing" for p in media.players())

    def _check_system(self) -> None:
        """Things the pet takes part in: packages being installed and a battery
        running out, and for Shade and Echo what signals.py tells. All are
        read from files the user may read; nobody else's are looked for."""
        if self.pet.paused:
            return
        self.pet.updating = PACMAN_LOCK.exists()
        self.pet.low_battery = battery_low()
        self.world.private = self.cfg.character == "shade" and self.privacy.on()
        self.world.thinking = self.cfg.character == "echo" and self.effort.on()
        if self.cfg.character == "echo" and self.guard.new():
            self.pet.alert()
            self._soon()

    # ── the loop ──────────────────────────────────────────────────────────

    def _soon(self) -> None:
        if self._timer.remainingTime() > MOVING:
            self._timer.start(0)

    def _tick(self) -> None:
        now = time.monotonic()
        # Hide and seek needs the windows, whatever the setting says.
        self.world.above = self.cfg.above or self.pet.game == "hide"
        self.pet.update(now - self._last)
        self._last = now
        self._after()
        delay = self.pet.delay_ms()
        if delay == MOVING:
            # One step per picture the screen can show, less what this one took.
            rate = min(max(self.window.screen().refreshRate(), 30.0), 165.0)
            delay = max(1, int(1000.0 / rate - (time.monotonic() - now) * 1000.0))
        self._timer.start(delay)

    def _after(self) -> None:
        p = self.pet
        # Over a fullscreen film or game the pet is not just asleep but gone.
        shown = not any(w.full for w in self.world.windows)
        if not shown and self._menu:
            self.closeMenu()
        frame = p.frame(self.manifest["animations"])
        things = []
        if p.ball:
            things.append({"name": f"ball{int(p.ball.turn / 0.785) % 8}", "x": round(p.ball.x), "y": round(p.ball.y)})
        for s in p.snacks:
            things.append({"name": s.kind, "x": round(s.x), "y": round(s.y)})
        if p.act == "eat":
            things.append({"name": p.meal if p.t < 0.6 else p.meal + "2" if p.t < 1.3 else "",
                           "x": round(p.x + p.facing * 11 * p.scale), "y": round(p.y)})
        if p.critter:
            things.append({"name": f"{p.critter.kind}{int(p.critter.t * 7) % 2}",
                           "x": round(p.critter.x), "y": round(p.critter.y),
                           "flip": p.critter.dir < 0})
        fronts = []
        there = p.presence()
        for name, x, y, front, flip in p.scene():
            (fronts if front else things).append({
                "name": name, "x": round(x), "y": round(y - (1 - there) * 5 * p.scale), "flip": flip, "o": round(there, 2)})
        line = p.string()
        if line:
            r = 6 * p.scale
            things.append({"name": f"ball{int(p.t * 2) % 8}", "x": round(line[2]), "y": round(line[3] + 2 * r)})
        clip = p.clip()
        state = (shown, p.anim, frame, round(p.x), round(p.drawn_y), p.facing, things,
                 [round(v) for v in clip] if clip else [], [round(v) for v in line] if line else [], fronts,
                 f"{p.character}_{p.guise}" if p.guise else p.character, p.opacity)
        if state != self._state:
            self._state = state
            self.changed.emit()
            self._mask()
        if p.fx:
            if shown and not p.paused:
                for kind, x, y in p.fx[:8]:
                    self.effect.emit(kind, x, y)
            p.fx.clear()
        for bump in p.bumps:
            if self.cfg.shake:
                self.senses.shake(*bump)
        p.bumps.clear()
        if p.say:
            key, fmt = p.say.pop()
            p.say.clear()
            self._set_bubble(_t(key, self.language, **fmt))
        if any(self.records.best.get(k) != v for k, v in p.records.items()):
            self.records.best.update(p.records)
            self.records.save()

    def _mask(self, force: bool = False) -> None:
        """Only the pet and its toys take the mouse; the rest is click-through."""
        if self.window is None:
            return
        if self._menu:
            region = QRegion(0, 0, int(self.world.w), int(self.world.h))
        else:
            p = self.pet
            region = QRegion(-10, -10, 1, 1)       # never empty: empty means "everywhere"
            if self._state and self._state[0] or force:
                top = p.drawn_y - p.height
                region = region.united(QRegion(int(p.x - p.half * 1.1), int(top), int(p.half * 2.2), int(p.height + 2)))
                clip = p.clip()
                if clip:
                    region = region.intersected(QRegion(*(int(v) for v in clip))).united(QRegion(-10, -10, 1, 1))
                if p.box():
                    region = region.united(QRegion(*(int(v) for v in p.box())))
                for b in p.stone_boxes():
                    region = region.united(QRegion(*(int(v) for v in b)))
                if p.ball:
                    r = p.ball.r * 1.4
                    region = region.united(QRegion(int(p.ball.x - r), int(p.ball.y - 2 * r), int(2 * r), int(2 * r)))
        self.window.setMask(region)

    def _set_bubble(self, text: str) -> None:
        if text != self._bubble:
            self._bubble = text
            self.bubble_changed.emit()
        if text:
            self._bubble_timer.start(3200)

    # ── the mouse, from pet.qml ───────────────────────────────────────────

    def _acted(self) -> None:
        self._after()
        self._soon()

    @pyqtSlot(float, float)
    def press(self, x, y):
        self.pet.press(x, y)
        self._acted()

    @pyqtSlot(float, float)
    def drag(self, x, y):
        # Events come faster than ticks; the trail needs their real times.
        self.pet.clock += min(0.05, time.monotonic() - self._last)
        self._last = time.monotonic()
        self.pet.drag(x, y)
        self._after()

    @pyqtSlot(float, float)
    def release(self, x, y):
        self.pet.release(x, y)
        self._acted()

    @pyqtSlot(float, float)
    def hover(self, x, y):
        self.pet.hover(x, y)

    @pyqtSlot(float, float)
    def openMenu(self, x, y):
        if self.pet.hits(x, y) and self.pet.game is None:
            if self.pet._free():
                self.pet.start("idle", 3600)     # waits for the answer
            self._menu = True
            self.menu_changed.emit()
            self._mask()

    @pyqtSlot()
    def closeMenu(self):
        if self._menu:
            self._menu = False
            if self.pet.act == "idle":
                self.pet.dur = self.pet.t + 0.6
            self.menu_changed.emit()
            self._mask()

    @pyqtSlot(str)
    def command(self, name: str) -> None:
        self.closeMenu()
        p = self.pet
        if name == "feed":
            p.feed()
        elif name == "ball":
            p.toggle_ball()
        elif name == "tag":
            p.start_tag()
        elif name == "hide":
            p.start_hide()
        elif name == "trick":
            p.do_something()
        elif name == "dance":
            p.dance()
        elif name == "trial":
            p.start_trial()
        elif name == "vigil":
            p.vigil()
        elif name == "provoke":
            p.provoke(3.0)
        elif name == "nap":
            p.nap()
        elif name == "above":
            settings.update_pet(above=not self.cfg.above)
        elif name == "screen":
            names = [s.name() for s in self._app.screens()]
            here = self.window.screen().name()
            settings.update_pet(screen=names[(names.index(here) + 1) % len(names)])
        elif name == "settings":
            QProcess.startDetached(sys.executable, [str(_MAIN_PY), "--page", "pet"])
        elif name == "away":
            settings.update_pet(enabled=False)
        elif name in settings.PET_CHARACTERS:
            settings.update_pet(character=name)
        self._acted()

    @pyqtSlot(str, result=str)
    def t(self, key: str) -> str:
        return _t(key, self.language)

    # ── what pet.qml binds to ─────────────────────────────────────────────

    @pyqtProperty(bool, notify=changed)
    def shown(self): return self._state[0] if self._state else True

    @pyqtProperty(str, notify=changed)
    def source(self):
        s = self._state
        return f"image://pet/{s[10]}/{s[1]}/{s[2]}/{self._pixels()}" if s else ""

    @pyqtProperty(float, notify=changed)
    def px(self): return self._state[3] if self._state else 0

    @pyqtProperty(float, notify=changed)
    def py(self): return self._state[4] if self._state else 0

    @pyqtProperty(bool, notify=changed)
    def flip(self): return bool(self._state) and self._state[5] < 0

    @pyqtProperty("QVariantList", notify=changed)
    def things(self): return self._state[6] if self._state else []

    @pyqtProperty(int, notify=changed)
    def thingCount(self): return len(self._state[6]) if self._state else 0

    @pyqtProperty("QVariantList", notify=changed)
    def fronts(self): return self._state[9] if self._state else []

    @pyqtProperty(int, notify=changed)
    def frontCount(self): return len(self._state[9]) if self._state else 0

    @pyqtProperty(float, notify=changed)
    def opacity(self): return self._state[11] if self._state else 1.0

    @pyqtProperty("QVariantList", notify=changed)
    def clipped(self): return self._state[7] if self._state else []

    @pyqtProperty("QVariantList", notify=changed)
    def string(self): return self._state[8] if self._state else []

    def _pixels(self) -> int:
        """Drawn at the screen's real pixels, so scaling never blurs it."""
        ratio = self.window.devicePixelRatio() if self.window else 1.0
        return max(1, round(self.cfg.size * ratio))

    @pyqtProperty(int, notify=configured)
    def pixels(self): return self._pixels()

    @pyqtProperty(int, notify=configured)
    def size(self): return self.cfg.size

    @pyqtProperty(str, notify=configured)
    def character(self): return self.cfg.character

    @pyqtProperty(bool, notify=configured)
    def above(self): return self.cfg.above

    @pyqtProperty(bool, notify=configured)
    def severalScreens(self): return len(self._app.screens()) > 1

    @pyqtProperty(str, notify=configured)
    def language_(self): return self.language

    @pyqtProperty(bool, notify=menu_changed)
    def stern(self): return self.pet.stern

    @pyqtProperty(bool, notify=menu_changed)
    def menuOpen(self): return self._menu

    @pyqtProperty(bool, notify=changed)
    def raised(self):
        """Shown over windows for now, whatever the setting: a game nobody can
        see is no game."""
        return self.cfg.above or self.pet.game is not None

    @pyqtProperty(bool, notify=changed)
    def ballOut(self): return self.pet.ball is not None

    @pyqtProperty("QVariantMap", constant=True)
    def props(self): return {k: v[2:] for k, v in self.manifest["props"].items()}

    @pyqtProperty(str, notify=bubble_changed)
    def bubble(self): return self._bubble


def run() -> int:
    if not settings.load().pet.enabled:
        return 0
    app = QGuiApplication(sys.argv[:1])
    app.setApplicationName("Maze Wallpaper")
    app.setDesktopFileName("maze-wallpaper")
    app.setQuitOnLastWindowClosed(False)
    if app.platformName() != "wayland":
        print("maze-wallpaper-pet: the pet needs a Wayland session", file=sys.stderr)
        return 1
    if already_running():
        return 0
    QLocalServer.removeServer(SINGLETON)
    server = QLocalServer()
    server.listen(SINGLETON)

    pet = PetApp(app)
    if not pet.begin():
        return 1
    # Python only notices a signal between events; the pet's own timer makes
    # sure there always is one soon.
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: app.quit())
    code = app.exec()
    pet.end()
    return code
