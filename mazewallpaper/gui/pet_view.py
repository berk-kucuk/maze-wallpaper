"""The Pet tab: switch the desktop pet on, choose which one, how big, how
lively, and whether windows may cover it."""
from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtCore import QSize, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QButtonGroup, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QVBoxLayout, QWidget,
)

from mazewallpaper.core.settings import PET_CHARACTERS, PET_SIZES
from mazewallpaper.gui.theme import ACTIVE_COLOR

_DATA = Path(__file__).resolve().parent.parent / "data" / "pets"
# What a card's pet does in turn; the selected one shows off, the rest idle.
_SHOW = (("walk", 16), ("happy", 12), ("dance", 32), ("idle", 8), ("walk", 12))


class _PetCard(QFrame):
    clicked = pyqtSignal(str)

    def __init__(self, name: str, title: str, subtitle: str, manifest: dict):
        super().__init__()
        self.name = name
        self.setObjectName("style_card")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._sheet = QPixmap(str(_DATA / f"{name}.png"))
        self._cell = QSize(*manifest["cell"])
        self._dense = manifest["dense"]
        self._anims = manifest["animations"]
        self._selected = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 16, 16, 16)
        lay.setSpacing(6)
        self._pic = QLabel()
        self._pic.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._pic.setMinimumSize(200, 184)
        lay.addWidget(self._pic)
        ttl = QLabel(title)
        ttl.setObjectName("title")
        ttl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(ttl)
        sub = QLabel(subtitle)
        sub.setObjectName("hint")
        sub.setWordWrap(True)
        sub.setAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
        lay.addWidget(sub, 1)
        self.show_frame(0)

    def set_selected(self, on: bool) -> None:
        self._selected = on
        self.setProperty("selected", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def show_frame(self, tick: int) -> None:
        if self._selected:
            i = tick % sum(n for _, n in _SHOW)
            for anim, n in _SHOW:
                if i < n:
                    break
                i -= n
        else:
            anim, i = "idle", 1 if tick % 30 == 7 else 0
        a = self._anims[anim]
        w, h, d = self._cell.width(), self._cell.height(), self._dense
        pm = self._sheet.copy((i % a["frames"]) * w * d, a["row"] * h * d, w * d, h * d)
        ratio = self.devicePixelRatioF()
        s = max(1, round(4 * ratio))
        pm = pm.scaled(w * s, h * s, transformMode=Qt.TransformationMode.FastTransformation)
        pm.setDevicePixelRatio(ratio)
        self._pic.setPixmap(pm)

    def mouseReleaseEvent(self, e) -> None:
        if e.button() == Qt.MouseButton.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit(self.name)
        super().mouseReleaseEvent(e)


class PetView(QScrollArea):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._c = controller
        t = controller.t
        self.setWidgetResizable(True)
        body = QWidget()
        self.setWidget(body)
        outer = QVBoxLayout(body)
        outer.setContentsMargins(28, 24, 28, 28)
        outer.setSpacing(16)

        # ── on/off ────────────────────────────────────────────────────────
        hero = QFrame()
        hero.setObjectName("card")
        hl = QHBoxLayout(hero)
        hl.setContentsMargins(24, 22, 24, 22)
        hl.setSpacing(24)
        text = QVBoxLayout()
        text.setSpacing(8)
        title = QLabel(t("pet_title"))
        title.setObjectName("big_title")
        text.addWidget(title)
        desc = QLabel(t("pet_desc"))
        desc.setObjectName("meta")
        desc.setWordWrap(True)
        text.addWidget(desc)
        row = QHBoxLayout()
        row.setSpacing(8)
        self._dot = QLabel("●")
        row.addWidget(self._dot)
        self._status = QLabel()
        row.addWidget(self._status)
        row.addStretch()
        text.addSpacing(4)
        text.addLayout(row)
        hl.addLayout(text, 1)
        self._toggle = QPushButton()
        self._toggle.setObjectName("primary")
        self._toggle.setMinimumWidth(150)
        self._toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self._toggle.clicked.connect(lambda: controller.set_pet(enabled=not controller.settings.pet.enabled))
        hl.addWidget(self._toggle, 0, Qt.AlignmentFlag.AlignVCenter)
        outer.addWidget(hero)

        def heading(key: str) -> QLabel:
            lbl = QLabel(t(key))
            lbl.setObjectName("label")
            return lbl

        # ── which one ─────────────────────────────────────────────────────
        manifest = json.loads((_DATA / "pets.json").read_text(encoding="utf-8"))
        outer.addWidget(heading("pet_choose"))
        cards = QGridLayout()
        cards.setSpacing(14)
        self._cards = []
        for i, name in enumerate(PET_CHARACTERS):
            card = _PetCard(name, t(f"pet_{name}"), t(f"pet_{name}_desc"), manifest)
            card.clicked.connect(lambda n: controller.set_pet(character=n))
            cards.addWidget(card, i // 3, i % 3)
            cards.setColumnStretch(i % 3, 1)
            self._cards.append(card)
        outer.addLayout(cards)

        # Who it is, and what it has to do with a maze.
        story = QFrame()
        story.setObjectName("card")
        sl = QVBoxLayout(story)
        sl.setContentsMargins(24, 18, 24, 20)
        sl.setSpacing(8)
        self._story_title = QLabel()
        self._story_title.setObjectName("title")
        sl.addWidget(self._story_title)
        self._story = QLabel()
        self._story.setWordWrap(True)
        sl.addWidget(self._story)
        outer.addWidget(story)

        # ── where ─────────────────────────────────────────────────────────
        outer.addWidget(heading("pet_where"))
        where = QHBoxLayout()
        where.setSpacing(14)
        self._where = []
        for above, key in ((False, "pet_behind"), (True, "pet_above")):
            card = QFrame()
            card.setObjectName("style_card")
            card.setCursor(Qt.CursorShape.PointingHandCursor)
            cl = QVBoxLayout(card)
            cl.setContentsMargins(18, 14, 18, 14)
            name = QLabel(t(key))
            f = name.font()
            f.setBold(True)
            name.setFont(f)
            cl.addWidget(name)
            sub = QLabel(t(key + "_desc"))
            sub.setObjectName("hint")
            sub.setWordWrap(True)
            cl.addWidget(sub)
            card.mouseReleaseEvent = lambda _e, a=above: controller.set_pet(above=a)
            where.addWidget(card, 1)
            self._where.append((above, card))
        outer.addLayout(where)

        # ── size, liveliness ──────────────────────────────────────────────
        box = QFrame()
        box.setObjectName("card")
        grid = QGridLayout(box)
        grid.setContentsMargins(24, 18, 24, 18)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(12)
        grid.setColumnMinimumWidth(0, 150)
        grid.setColumnStretch(1, 1)

        def chips(line: int, label: str, field: str, choices) -> list:
            lbl = QLabel(t(label))
            lbl.setObjectName("meta")
            grid.addWidget(lbl, line, 0)
            wrap = QHBoxLayout()
            wrap.setSpacing(8)
            group = QButtonGroup(box)
            group.setExclusive(True)
            made = []
            for value, key in choices:
                b = QPushButton(t(key))
                b.setProperty("chip", True)
                b.setCheckable(True)
                b.setCursor(Qt.CursorShape.PointingHandCursor)
                b.clicked.connect(lambda _c=False, v=value: controller.set_pet(**{field: v}))
                group.addButton(b)
                wrap.addWidget(b)
                made.append((value, b))
            wrap.addStretch()
            grid.addLayout(wrap, line, 1)
            return made

        self._sizes = chips(0, "pet_size", "size",
                            zip(PET_SIZES, ("pet_size_s", "pet_size_m", "pet_size_l", "pet_size_xl")))
        self._moods = chips(1, "pet_activity", "activity",
                            enumerate(("pet_calm", "pet_normal", "pet_playful")))
        self._shake = chips(2, "pet_shake", "shake", ((True, "pet_shake_on"), (False, "pet_shake_off")))
        self._screen = None
        screens = controller.screen_names()
        if len(screens) > 1:
            lbl = QLabel(t("pet_screen"))
            lbl.setObjectName("meta")
            grid.addWidget(lbl, 3, 0)
            self._screen = QComboBox()
            self._screen.addItem(t("pet_screen_primary"), "")
            for s in screens:
                self._screen.addItem(s, s)
            self._screen.activated.connect(lambda i: controller.set_pet(screen=self._screen.itemData(i)))
            grid.addWidget(self._screen, 3, 1, Qt.AlignmentFlag.AlignLeft)
        outer.addWidget(box)

        # ── how to play ───────────────────────────────────────────────────
        outer.addWidget(heading("pet_play"))
        play = QFrame()
        play.setObjectName("card")
        pl = QGridLayout(play)
        pl.setContentsMargins(24, 18, 24, 18)
        pl.setHorizontalSpacing(18)
        pl.setVerticalSpacing(8)
        pl.setColumnMinimumWidth(0, 150)
        pl.setColumnStretch(1, 1)
        for i in range(1, 8):
            a, b = QLabel(t(f"pet_how{i}")), QLabel(t(f"pet_how{i}_what"))
            b.setObjectName("meta")
            b.setWordWrap(True)
            pl.addWidget(a, i, 0, Qt.AlignmentFlag.AlignTop)
            pl.addWidget(b, i, 1)
        outer.addWidget(play)
        outer.addStretch()

        self._tick = 0
        self._timer = QTimer(self)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._animate)
        controller.pet_changed.connect(self._sync)
        self._sync()

    def _animate(self) -> None:
        self._tick += 1
        for c in self._cards:
            c.show_frame(self._tick)

    def _sync(self) -> None:
        p, t = self._c.settings.pet, self._c.t
        self._dot.setStyleSheet(f"color: {ACTIVE_COLOR if p.enabled else '#6a6a6a'};")
        self._status.setText(t("pet_on" if p.enabled else "pet_off"))
        self._toggle.setText(t("btn_pet_disable" if p.enabled else "btn_pet_enable"))
        for c in self._cards:
            c.set_selected(c.name == p.character)
        self._story_title.setText(t("pet_story", name=t(f"pet_{p.character}")))
        self._story.setText(t(f"pet_{p.character}_story"))
        for above, card in self._where:
            card.setProperty("selected", "true" if above == p.above else "false")
            card.style().unpolish(card)
            card.style().polish(card)
        for value, b in self._sizes:
            b.setChecked(value == p.size)
        for value, b in self._moods:
            b.setChecked(value == p.activity)
        for value, b in self._shake:
            b.setChecked(value == p.shake)
        if self._screen:
            self._screen.setCurrentIndex(max(0, self._screen.findData(p.screen)))

    def showEvent(self, e) -> None:
        super().showEvent(e)
        self._timer.start()

    def hideEvent(self, e) -> None:
        super().hideEvent(e)
        self._timer.stop()
