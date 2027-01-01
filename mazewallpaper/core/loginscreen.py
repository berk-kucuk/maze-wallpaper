"""The login screen (SDDM): which of Maze's designs it has.

It belongs to the whole computer, so changing it needs an administrator:
`maze-login-screen` (maze-branding) asks for the password through polkit and
accepts nothing but the name of a design.
"""
from __future__ import annotations

import configparser
import shutil
import subprocess
from pathlib import Path

from mazewallpaper.core.lockscreen import LAYOUTS

TOOL = "maze-login-screen"
THEME = Path("/usr/share/sddm/themes/maze")
GREETER = "sddm-greeter-qt6"
CANCELLED = (126, 127)      # pkexec: the password was not given


def available() -> bool:
    """False without a maze-branding that has the designs."""
    return shutil.which(TOOL) is not None


def design() -> str:
    """One of LAYOUTS, or "" while another theme is the login screen."""
    try:
        name = subprocess.run([TOOL, "status"], stdin=subprocess.DEVNULL, capture_output=True,
                              text=True, timeout=10).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return name if name in LAYOUTS else ""


def picture() -> Path | None:
    """The theme's wallpaper; theme.conf.user wins over theme.conf."""
    conf = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        conf.read([THEME / "theme.conf", THEME / "theme.conf.user"], encoding="utf-8")
    except (configparser.Error, UnicodeDecodeError):
        return None
    path = Path(conf.get("General", "background", fallback=""))
    return path if path.is_absolute() and path.is_file() else None
