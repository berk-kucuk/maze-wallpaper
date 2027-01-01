"""Pictures of the lock and login screens' designs, to choose one by.

They are drawn here after the real layouts (Stage.qml in maze-branding), larger
than life so that they can be read at this size.
"""
from __future__ import annotations

import getpass
import pwd
from pathlib import Path

from PyQt6.QtCore import QDateTime, QLocale, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QImage, QImageReader, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import QFrame, QGridLayout, QLabel, QVBoxLayout, QWidget

from mazewallpaper.core.lockscreen import PLASMA
from mazewallpaper.gui.settings_view import render_active_blur

_W, _H = 272, 153           # three fit side by side in the smallest window
_CW, _CH = 1280, 720        # what the designs are drawn on

_LEFT = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
_MIDDLE = Qt.AlignmentFlag.AlignCenter
_WHITE, _GREY = "#ffffff", "#b8ffffff"


def account() -> tuple[str, QImage]:
    """Name and picture, as both screens show them."""
    login = getpass.getuser()
    try:
        name = pwd.getpwnam(login).pw_gecos.split(",")[0] or login
    except KeyError:
        name = login
    for f in (Path("/var/lib/AccountsService/icons") / login, Path.home() / ".face.icon", Path.home() / ".face"):
        face = QImage(str(f))
        if not face.isNull():
            return name, face
    return name, QImage()


def load_picture(path: Path | None) -> QPixmap:
    """`path` no larger than the previews need."""
    if path is None or not path.is_file():
        return QPixmap()
    reader = QImageReader(str(path))
    reader.setDecideFormatFromContent(True)
    size = reader.size()
    if size.isValid() and size.width() > _CW:
        reader.setScaledSize(size.scaled(QSize(_CW, 10 * _CW), Qt.AspectRatioMode.KeepAspectRatio))
    return QPixmap.fromImage(reader.read())


def render_design(wall: QPixmap, design: str, user: tuple[str, QImage], password: str, ratio: float = 1.0,
                  *, clock: bool = True, song: str = "", other: str = "") -> QPixmap:
    """`design` while it asks for the password. `song`: what is playing, on the
    lock screen; `other`: a second account, on the login screen."""
    w, h = round(_W * ratio), round(_H * ratio)
    pm = QPixmap(w, h)
    pm.fill(QColor("black"))
    p = QPainter(pm)
    p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
    blurred = QPixmap()
    if not wall.isNull():
        blurred = render_active_blur(wall, 40, 10 if design != PLASMA else 35, w, h)
        if design == PLASMA:
            p.drawPixmap(0, 0, blurred)
        else:
            s = wall.scaled(w, h, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                            Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap((w - s.width()) // 2, (h - s.height()) // 2, s)
    p.scale(w / _CW, h / _CH)
    now, loc = QDateTime.currentDateTime(), QLocale()
    name, face = user

    def text(x: float, y: float, tw: float, s: str, px: int, colour: str = _WHITE, bold: bool = False,
             align=_LEFT) -> None:
        f = QFont("Inter Display")
        f.setPixelSize(px)
        f.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Medium)
        p.setFont(f)
        p.setPen(QColor(colour))
        p.drawText(QRectF(x, y, tw, px * 1.3), align,
                   p.fontMetrics().elidedText(s, Qt.TextElideMode.ElideRight, int(tw)))

    def box(r: QRectF, radius: float, fill: str, line: str = "#30ffffff", glass: str = "") -> None:
        """`glass`: the tint over the frosted wallpaper under the box."""
        path = QPainterPath()
        path.addRoundedRect(r, radius, radius)
        if glass:
            p.save()
            p.setClipPath(path)
            if not blurred.isNull():
                p.drawPixmap(QRectF(0, 0, _CW, _CH), blurred, QRectF(blurred.rect()))
            p.fillRect(r, QColor(glass))
            p.restore()
        p.setPen(QPen(QColor(line), 2))
        p.setBrush(QColor(fill))
        p.drawPath(path)

    def avatar(x: float, y: float, size: float) -> None:
        r = QRectF(x, y, size, size)
        path = QPainterPath()
        path.addEllipse(r)
        p.fillPath(path, QColor("#26262b"))
        if face.isNull():
            text(x, y + size * 0.2, size, name[:1].upper(), int(size * 0.45), bold=True, align=_MIDDLE)
            return
        side = min(face.width(), face.height())
        small = face.copy((face.width() - side) // 2, (face.height() - side) // 2, side, side).scaled(
            *([max(1, round(size * w / _CW))] * 2), transformMode=Qt.TransformationMode.SmoothTransformation)
        p.save()
        p.setClipPath(path)
        p.drawImage(r, small)
        p.restore()

    def field(x: float, y: float, fw: float, glass: str = "") -> None:
        box(QRectF(x, y, fw, 50), 12, "#1cffffff", "#50ffffff", glass)
        text(x + 18, y + 13, fw - 80, password, 19, "#a0ffffff")
        box(QRectF(x + fw - 43, y + 7, 36, 36), 8, "#e8ffffff", "#00ffffff")

    def dots(cx: float, cy: float) -> None:     # the power buttons
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor(_GREY), 3))
        for i in (-1, 0, 1):
            p.drawEllipse(QRectF(cx + i * 62 - 9, cy - 9, 18, 18))

    def player(x: float, y: float, pw: float) -> None:
        if not song:
            return
        box(QRectF(x, y, pw, 56), 12, "#14ffffff", glass="#8c08080a")
        text(x + 20, y + 15, pw - 90, song, 19)
        p.fillRect(QRectF(x + pw - 46, y + 17, 6, 22), QColor(_WHITE))
        p.fillRect(QRectF(x + pw - 32, y + 17, 6, 22), QColor(_WHITE))

    def second(x: float, y: float) -> None:     # another account to choose
        if other:
            box(QRectF(x, y, 42, 42), 21, "#26262b")
            text(x + 58, y + 9, 240, other, 19, _GREY)

    time = now.toString("HH:mm")
    day = loc.toString(now.date(), "d MMMM dddd" if loc.name().startswith("tr") else "dddd, d MMMM")

    if design == "side":
        box(QRectF(860, -4, 430, 730), 0, "#0affffff", glass="#a6060608")
        if clock:
            text(890, 86, 360, time, 92, bold=True, align=_MIDDLE)
            text(890, 200, 360, day, 22, _GREY, align=_MIDDLE)
        box(QRectF(884, 270, 372, 176), 18, "#12ffffff")
        avatar(906, 290, 58)
        text(980, 305, 260, name, 23, bold=True)
        field(906, 372, 328)
        second(908, 466)
        player(884, 466, 372)
        dots(1070, 650)
    elif design == "corner":
        if clock:
            text(58, 404, 560, time, 92, bold=True)
            text(62, 518, 500, day, 22, _GREY)
        avatar(62, 604, 58)
        text(138, 584, 320, name, 23, bold=True)
        field(138, 622, 328, "#8c08080a")
        player(858, 546, 360)
        dots(1148, 648)
    elif design == "focus":
        box(QRectF(-4, -4, _CW + 8, _CH + 8), 0, "#00ffffff", "#00ffffff", glass="#b8040405")
        if clock:
            text(0, 101, _CW, day, 22, _GREY, align=_MIDDLE)
            text(0, 129, _CW, time, 92, bold=True, align=_MIDDLE)
        avatar(594, 294, 92)
        text(340, 398, 600, name, 23, bold=True, align=_MIDDLE)
        field(476, 446, 328)
        if other:
            text(480, 512, 320, other, 18, _GREY, align=_MIDDLE)
        player(460, 548, 360)
        dots(640, 660)
    elif design == "card":
        box(QRectF(250, 150, 780, 400), 24, "#0affffff", glass="#a6060608")
        box(QRectF(632, 151, 397, 398), 23, "#0fffffff", "#14ffffff")
        if clock:
            text(284, 370, 340, time, 92, bold=True)
            text(288, 484, 340, day, 22, _GREY)
        avatar(667, 216, 92)
        text(667, 320, 328, name, 23, bold=True)
        if other:
            text(667, 354, 328, other, 18, _GREY)
        field(667, 404, 328)
        dots(640, 602)
        player(460, 640, 360)
    else:
        if clock:
            text(0, 66, _CW, loc.toString(now.time(), QLocale.FormatType.ShortFormat), 92, bold=True, align=_MIDDLE)
            text(0, 184, _CW, loc.toString(now.date(), QLocale.FormatType.LongFormat), 28, align=_MIDDLE)
        avatar(570, 276, 140)
        text(340, 428, 600, name, 27, align=_MIDDLE)
        box(QRectF(480, 478, 320, 48), 7, "#c8141414", "#60ffffff")
        text(496, 490, 280, password, 19, "#9effffff")
        player(460, 600, 360)
    p.end()
    pm.setDevicePixelRatio(ratio)
    return pm


class _Card(QFrame):
    clicked = pyqtSignal(str)

    def __init__(self, name: str, title: str):
        super().__init__()
        self.name = name
        self.setObjectName("style_card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(title)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(7)
        self.picture = QLabel()
        self.picture.setFixedSize(_W, _H)
        lay.addWidget(self.picture)
        lay.addWidget(QLabel(title), 0, Qt.AlignmentFlag.AlignHCenter)

    def set_selected(self, on: bool) -> None:
        self.setProperty("selected", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mouseReleaseEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit(self.name)
        super().mouseReleaseEvent(e)

    def keyPressEvent(self, e) -> None:
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.clicked.emit(self.name)
        else:
            super().keyPressEvent(e)


class DesignCards(QWidget):
    chosen = pyqtSignal(str)

    def __init__(self, t, names: tuple[str, ...]):
        super().__init__()
        grid = QGridLayout(self)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(12)
        self._cards = [_Card(n, t(f"design_{n}")) for n in names]
        for i, card in enumerate(self._cards):
            card.clicked.connect(self.chosen)
            grid.addWidget(card, i // 3, i % 3)
        grid.setColumnStretch(3, 1)

    def select(self, name: str) -> None:
        for card in self._cards:
            card.set_selected(card.name == name)

    def draw(self, render) -> None:
        for card in self._cards:
            card.picture.setPixmap(render(card.name))
