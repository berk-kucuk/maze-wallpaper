/*
    SPDX-FileCopyrightText: 2026 Berk Küçük <berkkucukk@proton.me>
    SPDX-License-Identifier: GPL-3.0-or-later

    The pet's senses. A Wayland program cannot see the cursor or other windows,
    so this small script, loaded into KWin while the pet is running, tells it.

    It sends positions and sizes only — never a title, a class or a picture —
    to a D-Bus name on the user's own session bus.
*/
const SERVICE = "com.mazelinux.WallpaperPet";
const PATH = "/Pet";
const IFACE = "com.mazelinux.WallpaperPet";

let lastCursor = 0;

const cursorTimer = new QTimer();
cursorTimer.singleShot = true;
cursorTimer.interval = 50;
cursorTimer.timeout.connect(sendCursor);

const windowTimer = new QTimer();
windowTimer.singleShot = true;
windowTimer.interval = 16;
windowTimer.timeout.connect(sendWindows);

function sendCursor() {
    lastCursor = Date.now();
    const p = workspace.cursorPos;
    callDBus(SERVICE, PATH, IFACE, "cursor", Math.round(p.x) + "," + Math.round(p.y));
}

function cursorMoved() {
    if (cursorTimer.active) return;
    if (Date.now() - lastCursor >= 50) sendCursor();
    else cursorTimer.start();
}

function onCurrentDesktop(w) {
    return w.onAllDesktops || w.desktops.length === 0
        || w.desktops.some(d => d === workspace.currentDesktop);
}

// Panels, and windows a user can handle. Other layer surfaces — the pet's own
// see-through window among them — look like ordinary windows to KWin, except
// that nobody can move or resize them.
function counts(w) {
    if (w.dock) return true;
    return (w.normalWindow || w.dialog) && (w.moveable || w.resizeable || w.fullScreen);
}

function sendWindows() {
    const out = [];
    for (const w of workspace.stackingOrder) {      // bottom to top
        if (!w || w.deleted || w.minimized || w.hidden) continue;
        if (!counts(w) || !onCurrentDesktop(w)) continue;
        const g = w.frameGeometry;
        out.push([String(w.internalId), Math.round(g.x), Math.round(g.y),
                  Math.round(g.width), Math.round(g.height), w.dock ? 1 : 0, w.fullScreen ? 1 : 0,
                  w.active ? 1 : 0]);
    }
    callDBus(SERVICE, PATH, IFACE, "windows", JSON.stringify(out));
}

function windowsChanged() {
    if (!windowTimer.active) windowTimer.start();
}

function watch(w) {
    if (!w || (!w.dock && !w.normalWindow && !w.dialog)) return;
    for (const s of ["frameGeometryChanged", "minimizedChanged", "hiddenChanged",
                     "fullScreenChanged", "desktopsChanged"]) {
        if (w[s]) w[s].connect(windowsChanged);
    }
}

workspace.stackingOrder.forEach(watch);
workspace.windowAdded.connect(w => { watch(w); windowsChanged(); });
workspace.windowRemoved.connect(windowsChanged);
workspace.windowActivated.connect(windowsChanged);
workspace.currentDesktopChanged.connect(windowsChanged);
workspace.screensChanged.connect(windowsChanged);
if (workspace.stackingOrderChanged) workspace.stackingOrderChanged.connect(windowsChanged);
workspace.cursorPosChanged.connect(cursorMoved);

sendCursor();
sendWindows();
