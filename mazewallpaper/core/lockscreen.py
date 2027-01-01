"""The Plasma lock screen: its design, its picture and what is shown on it.

Between Maze's lock screen and Plasma's, `maze-lockscreen` (maze-branding)
switches; it asks for no root and takes effect at the next login. Which of
Maze's designs it is, and the rest, stand in Plasma's own kscreenlockerrc, which the lock screen reads each time it appears; System
Settings > Screen Locking edits the same keys, so nothing is stored twice.
"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from urllib.parse import unquote, urlparse

from mazewallpaper import LOCK_PLUGIN_ID
from mazewallpaper.core import thumbs
from mazewallpaper.core.library import Wallpaper
from mazewallpaper.core.plasma import PlasmaError

# Maze's designs, by their names in maze-branding's Stage.qml; the login screen
# has the same four. The first is what it shows when none is chosen.
LAYOUTS = ("side", "corner", "focus", "card")
PLASMA = "plasma"
MAZE_SHELL, PLASMA_SHELL = "com.mazelinux.desktop", "org.kde.plasma.desktop"
_LAYOUT_OPTION = Path(f"/usr/share/plasma/shells/{MAZE_SHELL}/contents/lockscreen/config.xml")
CLOCK_ALWAYS, CLOCK_UNLOCKING, CLOCK_NEVER = "always", "unlocking", "never"
CLOCKS = (CLOCK_ALWAYS, CLOCK_UNLOCKING, CLOCK_NEVER)

GREETER = Path("/usr/lib/kscreenlocker_greet")
_FILE = "kscreenlockerrc"
_OPTIONS = ("Greeter", "LnF", "General")
_IMAGE = ("Greeter", "Wallpaper", "org.kde.image", "General")
_VIDEO = ("Greeter", "Wallpaper", LOCK_PLUGIN_ID, "General")


def _run(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise PlasmaError(str(e)) from e
    if r.returncode != 0:
        raise PlasmaError(r.stderr.strip() or f"{cmd[0]} failed")
    return r.stdout.strip()


def _groups(groups: tuple[str, ...]) -> list[str]:
    return [a for g in groups for a in ("--group", g)]


def _read(groups: tuple[str, ...], key: str, default: str) -> str:
    try:
        return _run(["kreadconfig6", "--file", _FILE, *_groups(groups), "--key", key, "--default", default])
    except PlasmaError:
        return default


def _write_bool(key: str, on: bool) -> None:
    _run(["kwriteconfig6", "--file", _FILE, *_groups(_OPTIONS), "--key", key,
          "--type", "bool", "true" if on else "false"])


# ── design ────────────────────────────────────────────────────────────────

def design_available() -> bool:
    """False without a maze-branding that has Maze's designs."""
    return shutil.which("maze-lockscreen") is not None and _LAYOUT_OPTION.exists()


def _maze_is_on() -> bool:
    return _run(["maze-lockscreen", "status"]) == "on"


def design() -> str:
    """One of LAYOUTS, or PLASMA."""
    try:
        if not design_available() or not _maze_is_on():
            return PLASMA
    except PlasmaError:
        return PLASMA
    name = _read(_OPTIONS, "layout", LAYOUTS[0])
    return name if name in LAYOUTS else LAYOUTS[0]


def set_design(name: str) -> None:
    if name == PLASMA:
        _run(["maze-lockscreen", "off"])
        return
    _run(["kwriteconfig6", "--file", _FILE, *_groups(_OPTIONS), "--key", "layout", name])
    if not _maze_is_on():
        _run(["maze-lockscreen", "on"])


def shell(name: str) -> str:
    """The Plasma shell package that holds the design."""
    return PLASMA_SHELL if name == PLASMA else MAZE_SHELL


# ── what is shown ─────────────────────────────────────────────────────────

def clock() -> str:
    if _read(_OPTIONS, "alwaysShowClock", "true") == "false":
        return CLOCK_NEVER
    return CLOCK_UNLOCKING if _read(_OPTIONS, "hideClockWhenIdle", "false") == "true" else CLOCK_ALWAYS


def set_clock(when: str) -> None:
    _write_bool("alwaysShowClock", when != CLOCK_NEVER)
    _write_bool("hideClockWhenIdle", when == CLOCK_UNLOCKING)


def media_controls() -> bool:
    return _read(_OPTIONS, "showMediaControls", "true") != "false"


def set_media_controls(on: bool) -> None:
    _write_bool("showMediaControls", on)


# ── picture ───────────────────────────────────────────────────────────────

def image() -> Path | None:
    """The picture or video on the lock screen; None when it is neither.
    A wallpaper chosen in System Settings may be a package folder."""
    plugin = _read(("Greeter",), "WallpaperPlugin", "org.kde.image")
    if plugin not in ("org.kde.image", LOCK_PLUGIN_ID):
        return None
    value = _read(_IMAGE, "Image", "") if plugin == "org.kde.image" else _read(_VIDEO, "Source", "")
    path = unquote(urlparse(value).path) if value.startswith("file:") else value
    return Path(path) if path.startswith("/") else None


def find(path: Path | None, items: list[Wallpaper]) -> Wallpaper | None:
    """The library's wallpaper that `path` shows."""
    if path is None:
        return None
    path = path.resolve()
    folder = path.is_dir()
    for w in items:
        source = Path(w.source).resolve()
        if path in (source, thumbs.poster_path(w).resolve()) or (folder and source.is_relative_to(path)):
            return w
    return None
