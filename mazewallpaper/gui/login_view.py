"""The Login screen tab: which of Maze's designs SDDM shows."""
from __future__ import annotations

import shutil

from PyQt6.QtCore import QProcess, QTimer
from PyQt6.QtGui import QPixmap
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout, QWidget

from mazewallpaper.core import loginscreen
from mazewallpaper.core.lockscreen import LAYOUTS
from mazewallpaper.gui.design_cards import DesignCards, account, load_picture, render_design


class LoginView(QScrollArea):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self._c = controller
        t = controller.t
        self._design = ""
        self._user = account()
        self._wall = QPixmap()
        self._wall_path = None
        self._asked = ""                    # the design waiting for the password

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

        outer.addWidget(text("lock_design", "label"))
        self._cards = DesignCards(t, LAYOUTS)
        self._cards.chosen.connect(self._on_design)
        outer.addWidget(self._cards)
        self._other = text("login_other", "hint")
        outer.addWidget(self._other)
        outer.addWidget(text("login_hint", "hint"))
        self._missing = text("login_missing", "hint")
        outer.addWidget(self._missing)

        outer.addSpacing(10)
        row = QHBoxLayout()
        row.setSpacing(8)
        self._attempt = QPushButton(t("lock_try"))
        self._attempt.clicked.connect(self._try)
        row.addWidget(self._attempt)
        themes = QPushButton(t("login_themes"))
        themes.clicked.connect(lambda: QProcess.startDetached("systemsettings", ["kcm_sddm"]))
        row.addWidget(themes)
        row.addStretch()
        outer.addLayout(row)
        outer.addWidget(text("login_try_hint", "hint"))
        outer.addStretch()

        self._tool = QProcess(self)         # the page can go while the password is asked
        self._tool.finished.connect(self._on_done)
        self._tool.errorOccurred.connect(self._on_error)
        self._minute = QTimer(self)         # the previews show the time
        self._minute.setInterval(20_000)
        self._minute.timeout.connect(self._draw)

    def _refresh(self) -> None:
        """System Settings changes the same things, so read them again."""
        there = loginscreen.available()
        self._design = loginscreen.design() if there else ""
        self._cards.select(self._asked or self._design)
        self._cards.setEnabled(there and not self._asked)
        self._other.setVisible(there and not self._design)
        self._missing.setVisible(not there)
        self._attempt.setEnabled(bool(self._design) and shutil.which(loginscreen.GREETER) is not None)
        path = loginscreen.picture()
        if path != self._wall_path or self._wall.isNull():
            self._wall_path, self._wall = path, load_picture(path)
        self._draw()

    def _draw(self) -> None:
        t = self._c.t
        self._cards.draw(lambda name: render_design(
            self._wall, name, self._user, t("lock_password"), self.devicePixelRatioF(),
            other=t("login_other_user")))

    # ── actions ───────────────────────────────────────────────────────────

    def _on_design(self, name: str) -> None:
        if name == self._design or self._asked:
            return
        self._asked = name
        self._cards.select(name)
        self._cards.setEnabled(False)
        self._tool.start(loginscreen.TOOL, [name])      # asks through polkit

    def _on_done(self, code: int, status: QProcess.ExitStatus) -> None:
        name, self._asked = self._asked, ""
        self._refresh()
        if self._design == name:
            self._c.message.emit(self._c.t("login_set", name=self._c.t(f"design_{name}")), False)
        elif code not in loginscreen.CANCELLED or status != QProcess.ExitStatus.NormalExit:
            err = bytes(self._tool.readAllStandardError()).decode(errors="replace").strip()
            self._c.message.emit(self._c.t("login_failed", err=err or loginscreen.TOOL), True)

    def _on_error(self, error: QProcess.ProcessError) -> None:
        if error == QProcess.ProcessError.FailedToStart:    # then finished() never comes
            self._asked = ""
            self._refresh()
            self._c.message.emit(self._c.t("login_failed", err=self._tool.errorString()), True)

    def _try(self) -> None:
        QProcess.startDetached(loginscreen.GREETER, ["--test-mode", "--theme", str(loginscreen.THEME)])

    def showEvent(self, e) -> None:
        super().showEvent(e)
        self._refresh()
        self._minute.start()

    def hideEvent(self, e) -> None:
        super().hideEvent(e)
        self._minute.stop()
