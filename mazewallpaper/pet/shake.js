/*
    SPDX-FileCopyrightText: 2026 Berk Küçük <berkkucukk@proton.me>
    SPDX-License-Identifier: GPL-3.0-or-later

    The Minotaur ran into a window: shake it by a few pixels and put it back
    exactly where it was. Loaded for one bump, then unloaded. app.py fills in
    ID, DX and DY.
*/
const ID = "@ID@", DX = @DX@, DY = @DY@;
const STEPS = [6, -5, 4, -2, 1, 0];

const win = workspace.stackingOrder.find(w => String(w.internalId) === ID);

// Not the window being used, and none whose place is not its own.
function allowed(w) {
    if (!w || w.deleted || w.active || w.minimized || w.fullScreen || w.move || w.resize
        || !w.moveable || w.tile || !w.normalWindow) return false;
    const area = workspace.clientArea(KWin.MaximizeArea, w), g = w.frameGeometry;
    return g.width < area.width - 1 && g.height < area.height - 1;
}

if (allowed(win)) {
    const x = win.frameGeometry.x, y = win.frameGeometry.y;
    let i = 0, put = [x, y];
    const timer = new QTimer();
    timer.interval = 32;
    timer.timeout.connect(() => {
        const g = win.deleted ? null : win.frameGeometry;
        // Someone else moved it meanwhile: it is theirs, leave it there.
        if (!g || win.move || win.resize || g.x !== put[0] || g.y !== put[1]) {
            timer.stop();
            return;
        }
        put = [x + DX * STEPS[i], y + DY * STEPS[i]];
        win.frameGeometry = { x: put[0], y: put[1], width: g.width, height: g.height };
        if (++i >= STEPS.length) timer.stop();
    });
    timer.start();
}
