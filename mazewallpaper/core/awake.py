"""Keeping the computer awake while the lock screen is up, when plugged in.

Two halves, because Plasma treats them differently:

* The screen. PowerDevil ignores every request to keep the screen on once it is
  locked, so its own setting is changed: "turn off screen when locked", on AC
  power only. What stood there before is put back when this is switched off.
* Sleep. PowerDevil does honour a request not to sleep. The background helper
  holds one only while the screen is locked and the computer is plugged in, so
  nothing changes for the unlocked desktop. Closing the lid and the sleep
  buttons still work; only sleeping by itself is held back.
"""
from __future__ import annotations

from PyQt6.QtCore import QMetaType, QObject, pyqtSlot
from PyQt6.QtDBus import QDBusArgument, QDBusConnection, QDBusInterface, QDBusMessage

from mazewallpaper.core.lockscreen import _groups, _run

_RC = ["--file", "powerdevilrc", *_groups(("AC", "Display")), "--key", "TurnOffDisplayIdleTimeoutWhenLockedSec"]
# Seconds. PowerDevil has no "never" for the locked screen, and KIdleTime
# counts milliseconds in an int, which ends near 24 days.
FOREVER = str(14 * 24 * 3600)

_POWER = ("org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement/PolicyAgent",
          "org.kde.Solid.PowerManagement.PolicyAgent")
_SAVER = ("org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver")
_NO_SLEEP = 1       # PolicyAgent::InterruptSession


def set_screen_on(on: bool, before: str = "") -> str:
    """Returns what to pass as `before` next time: Plasma's value until now,
    "" for its default."""
    now = _run(["kreadconfig6", *_RC])
    if on:
        if now != FOREVER:
            before = now
            _run(["kwriteconfig6", *_RC, FOREVER])
    else:
        # A time chosen in System Settings since then is the user's; keep it.
        if now == FOREVER:
            _run(["kwriteconfig6", *_RC, *([before] if before else ["--delete", ""])])
        before = ""
    iface = QDBusInterface("org.kde.Solid.PowerManagement", "/org/kde/Solid/PowerManagement",
                           "org.kde.Solid.PowerManagement", QDBusConnection.sessionBus())
    iface.call("reparseConfiguration")
    iface.call("refreshStatus")
    return before


def on_battery() -> bool:
    iface = QDBusInterface("org.freedesktop.UPower", "/org/freedesktop/UPower",
                           "org.freedesktop.UPower", QDBusConnection.systemBus())
    return iface.property("OnBattery") is True


def _uint(value: int) -> QDBusArgument:
    arg = QDBusArgument()
    arg.add(value, QMetaType.Type.UInt.value)
    return arg


class Awake(QObject):
    """Holds back sleep while the screen is locked. PowerDevil drops the
    request by itself when this process ends."""

    def __init__(self):
        super().__init__()
        self.enabled = False
        self._cookie: int | None = None
        QDBusConnection.sessionBus().connect(*_SAVER, "ActiveChanged", self._on_lock)
        self.locked = self._call(_SAVER, "GetActive") is True

    @staticmethod
    def _call(where: tuple[str, str, str], method: str, *args):
        reply = QDBusInterface(*where, QDBusConnection.sessionBus()).call(method, *args)
        if reply.type() != QDBusMessage.MessageType.ReplyMessage or not reply.arguments():
            return None
        return reply.arguments()[0]

    @pyqtSlot(bool)
    def _on_lock(self, active: bool) -> None:
        self.locked = active
        self.update()

    def update(self) -> None:
        want = self.enabled and self.locked and not on_battery()
        if want and self._cookie is None:
            self._cookie = self._call(_POWER, "AddInhibition", _uint(_NO_SLEEP),
                                      "Maze Wallpaper", "Keeps the lock screen on")
        elif not want and self._cookie is not None:
            self._call(_POWER, "ReleaseInhibition", _uint(self._cookie))
            self._cookie = None
