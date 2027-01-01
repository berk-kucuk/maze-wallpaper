"""The Lock screen tab: its design, its wallpaper and what it shows.

"""
from __future__ import annotations

from PyQt6.QtCore import QProcess, QProcessEnvironment, QSize, Qt, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QListView,
    QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from mazewallpaper.core import lockscreen
from mazewallpaper.core.lockscreen import CLOCK_NEVER, CLOCKS, LAYOUTS, PLASMA
from mazewallpaper.gui.design_cards import DesignCards, account, load_picture, render_design
from mazewallpaper.gui.gallery import (
    CURRENT_ROLE, WALLPAPER_ROLE, CardDelegate, WallpaperModel,
)

_STRIP = QSize(196, 160)


class _LockModel(WallpaperModel):
    """The library, with what is on the lock screen as the current one."""
    lock_id = ""

    def data(self, index, role: int = Qt.ItemDataRole.DisplayRole):
        if role == CURRENT_ROLE:
            wp = super().data(index, WALLPAPER_ROLE)
            return wp is not None and wp.id == self.lock_id
        return super().data(index, role)

    def set_lock_id(self, wid: str) -> None:
        if wid != self.lock_id:
            self.lock_id = wid
            self._on_current(wid)


class _LockDelegate(CardDelegate):
    current_badge = "on_lock"


class LockView(QScrollArea):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._c = controller
        t = controller.t
        self._design = lockscreen.design()
        self._user = account()
        self._wall = QPixmap()

        self.setWidgetResizable(True)
        body = QWidget()
        self.setWidget(body)
        outer = QVBoxLayout(body)
        outer.setContentsMargins(28, 22, 28, 28)
        outer.setSpacing(12)

        def text(key: str, kind: str) -> QLabel:
            lbl = QLabel(t(key))
            lbl.setObjectName(kind)
            lbl.setWordWrap(kind == "hint")
            return lbl

        # ── design ────────────────────────────────────────────────────────
        # Without maze-branding there is nothing to choose; the one card still
        # shows what the settings below do.
        choice = lockscreen.design_available()
        outer.addWidget(text("lock_design", "label"))
        self._cards = DesignCards(t, (*LAYOUTS, PLASMA) if choice else (PLASMA,))
        self._cards.select(self._design)
        self._cards.chosen.connect(self._on_design)
        outer.addWidget(self._cards)
        if choice:
            outer.addWidget(text("lock_design_hint", "hint"))

        # ── wallpaper ─────────────────────────────────────────────────────
        outer.addSpacing(10)
        outer.addWidget(text("lock_wallpaper", "label"))
        self._follow = QCheckBox(t("lock_follow"))
        self._follow.setChecked(controller.settings.lock_screen)
        self._follow.toggled.connect(controller.set_lock_screen)
        outer.addWidget(self._follow)
        outer.addWidget(text("lock_hint", "hint"))

        self._model = _LockModel(controller)
        self._strip = QListView()
        self._strip.setObjectName("gallery")
        self._strip.setViewMode(QListView.ViewMode.IconMode)
        self._strip.setMovement(QListView.Movement.Static)
        self._strip.setWrapping(False)
        self._strip.setGridSize(_STRIP)
        self._strip.setFixedHeight(_STRIP.height() + 10)
        self._strip.setMouseTracking(True)
        self._strip.setSelectionMode(QListView.SelectionMode.NoSelection)
        self._strip.setHorizontalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self._strip.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._strip.setModel(self._model)
        self._strip.setItemDelegate(_LockDelegate(controller, self._strip))
        self._strip.clicked.connect(lambda i: controller.set_lock_wallpaper(i.data(WALLPAPER_ROLE)))
        outer.addWidget(self._strip)
        live = QCheckBox(t("lock_live"))
        live.setChecked(controller.settings.lock_live)
        live.toggled.connect(controller.set_lock_live)
        outer.addWidget(live)

        # ── what it shows ─────────────────────────────────────────────────
        outer.addSpacing(10)
        outer.addWidget(text("lock_shown", "label"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(2, 1)
        grid.addWidget(text("lock_clock", "meta"), 0, 0)
        self._clock = QComboBox()
        for when in CLOCKS:
            self._clock.addItem(t(f"clock_{when}"), when)
        grid.addWidget(self._clock, 0, 1)
        self._media = QCheckBox(t("lock_media"))
        grid.addWidget(self._media, 1, 0, 1, 3)
        outer.addLayout(grid)
        self._read_options()
        self._clock.currentIndexChanged.connect(self._on_clock)
        self._media.toggled.connect(self._on_media)

        # ── while locked ──────────────────────────────────────────────────
        outer.addSpacing(10)
        outer.addWidget(text("lock_while", "label"))
        self._awake = QCheckBox(t("lock_awake"))
        self._awake.setChecked(controller.settings.lock_awake)
        self._awake.toggled.connect(self._on_awake)
        outer.addWidget(self._awake)
        outer.addWidget(text("lock_awake_hint", "hint"))

        # ── try it, and the rest of Plasma's settings ─────────────────────
        outer.addSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(8)
        attempt = QPushButton(t("lock_try"))
        attempt.setEnabled(lockscreen.GREETER.exists())
        attempt.clicked.connect(self._try)
        row.addWidget(attempt)
        when = QPushButton(t("lock_when"))
        when.clicked.connect(lambda: QProcess.startDetached("systemsettings", ["kcm_screenlocker"]))
        row.addWidget(when)
        row.addStretch()
        outer.addLayout(row)
        outer.addWidget(text("lock_try_hint", "hint"))
        outer.addStretch()

        self._minute = QTimer(self)         # the previews show the time
        self._minute.setInterval(20_000)
        self._minute.timeout.connect(self._draw)

        controller.lock_changed.connect(self._sync_follow)
        controller.lock_image_changed.connect(self._refresh)
        controller.library_changed.connect(self._refresh)
        controller.thumb_ready.connect(self._on_thumb)

    # ── state ─────────────────────────────────────────────────────────────

    def _read_options(self) -> None:
        for w in (self._clock, self._media):
            w.blockSignals(True)
        self._clock.setCurrentIndex(CLOCKS.index(lockscreen.clock()))
        self._media.setChecked(lockscreen.media_controls())
        for w in (self._clock, self._media):
            w.blockSignals(False)

    def _refresh(self) -> None:
        """System Settings changes the same things, so read them again."""
        if not self.isVisible():
            return
        path = lockscreen.image()
        wp = lockscreen.find(path, self._c.items)
        self._model.set_lock_id(wp.id if wp else "")
        if wp:
            thumb = self._c.request_thumb(wp)
            self._wall = QPixmap(thumb) if thumb else QPixmap()
        else:
            self._wall = load_picture(path)
        self._draw()

    def _draw(self) -> None:
        song = self._c.t("lock_song") if self._media.isChecked() else ""
        self._cards.draw(lambda name: render_design(
            self._wall, name, self._user, self._c.t("lock_password"), self.devicePixelRatioF(),
            clock=self._clock.currentData() != CLOCK_NEVER, song=song))

    def _on_thumb(self, wid: str, _path: str) -> None:
        if wid == self._model.lock_id:
            self._refresh()

    def _sync_follow(self, on: bool) -> None:
        self._follow.blockSignals(True)
        self._follow.setChecked(on)
        self._follow.blockSignals(False)

    # ── actions ───────────────────────────────────────────────────────────

    def _on_design(self, name: str) -> None:
        if name == self._design or not self._c.change_lock(lockscreen.set_design, name):
            return
        # Plasma reads which of the two lock screens to use when you log in,
        # but Maze's design each time the screen locks.
        key = "lock_design_login" if PLASMA in (name, self._design) else "lock_design_now"
        self._design = name
        self._cards.select(name)
        self._c.message.emit(self._c.t(key, name=self._c.t(f"design_{name}")), False)

    def _on_clock(self, _i: int) -> None:
        if not self._c.change_lock(lockscreen.set_clock, self._clock.currentData()):
            self._read_options()
        self._draw()

    def _on_media(self, on: bool) -> None:
        if not self._c.change_lock(lockscreen.set_media_controls, on):
            self._read_options()
        self._draw()

    def _on_awake(self, on: bool) -> None:
        self._c.set_lock_awake(on)
        self._awake.blockSignals(True)      # it may have failed
        self._awake.setChecked(self._c.settings.lock_awake)
        self._awake.blockSignals(False)

    def _try(self) -> None:
        shell = lockscreen.shell(self._design)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PLASMA_DEFAULT_SHELL", shell)       # where it takes its options from
        greeter = QProcess()
        greeter.setProgram(str(lockscreen.GREETER))
        greeter.setArguments(["--testing", "--shell", shell])
        greeter.setProcessEnvironment(env)
        greeter.startDetached()

    def showEvent(self, e) -> None:
        super().showEvent(e)
        self._read_options()
        self._refresh()
        # Bring the lock screen's wallpaper into view.
        self._strip.scrollTo(self._model.index_of(self._model.lock_id))
        self._minute.start()

    def hideEvent(self, e) -> None:
        super().hideEvent(e)
        self._minute.stop()
