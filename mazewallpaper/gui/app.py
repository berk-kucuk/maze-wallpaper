"""Application entry point."""
from __future__ import annotations

import sys

from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import QApplication

from mazewallpaper.gui.controller import Controller
from mazewallpaper.gui.icons import app_icon
from mazewallpaper.gui.theme import get_stylesheet
from mazewallpaper.gui.window import MainWindow

_SINGLETON_NAME = "maze-wallpaper-singleton"


def _split_args(argv: list[str]) -> tuple[str, list[str]]:
    """(page to open, files to import)"""
    args, page = list(argv), ""
    if "--page" in args:
        i = args.index("--page")
        page = args[i + 1] if i + 1 < len(args) else ""
        del args[i:i + 2]
    return page, [a for a in args if not a.startswith("-")]


def _activate_running_instance(page: str) -> bool:
    sock = QLocalSocket()
    sock.connectToServer(_SINGLETON_NAME)
    if sock.waitForConnected(300):
        sock.write(f"show {page}".encode())
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def run() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Maze Wallpaper")
    app.setApplicationDisplayName("Maze Wallpaper")
    app.setOrganizationName("maze")
    # Matches StartupWMClass in maze-wallpaper.desktop.
    app.setDesktopFileName("maze-wallpaper")
    app.setWindowIcon(app_icon())

    page, files = _split_args(sys.argv[1:])
    if _activate_running_instance(page):
        return 0
    QLocalServer.removeServer(_SINGLETON_NAME)
    singleton = QLocalServer()
    singleton.listen(_SINGLETON_NAME)

    controller = Controller()
    app.setStyleSheet(get_stylesheet(controller.settings.theme))
    controller.theme_changed.connect(lambda t: app.setStyleSheet(get_stylesheet(t)))

    window = MainWindow(controller)

    def _raise() -> None:
        conn = singleton.nextPendingConnection()
        if conn is not None:
            if conn.waitForReadyRead(200):
                window.show_page(bytes(conn.readAll()).decode(errors="replace").partition(" ")[2])
            conn.disconnectFromServer()
        window.showNormal()
        window.raise_()
        window.activateWindow()

    singleton.newConnection.connect(_raise)

    # Files passed on the command line (e.g. "Open with Maze Wallpaper" from
    # Dolphin) go straight into the library.
    if files:
        controller.import_files(files)

    window.show_page(page)
    window.show()
    return app.exec()
