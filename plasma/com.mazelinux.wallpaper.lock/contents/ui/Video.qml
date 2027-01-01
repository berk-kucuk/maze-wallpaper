/*
    SPDX-FileCopyrightText: 2026 Berk Küçük <berkkucukk@proton.me>
    SPDX-License-Identifier: GPL-3.0-or-later

    The looping video, always silent. While the screen is off nothing is drawn,
    and the video stops until something is again.
*/
import QtQuick
import QtMultimedia

Item {
    id: video
    property url source
    property int fillMode: 2
    property real rate: 1

    property bool drawn: true           // since the last look
    property bool screenOff: false

    Connections {
        target: video.Window.window
        function onFrameSwapped() {
            video.drawn = true;
            video.screenOff = false;
        }
    }
    Timer {
        interval: 2000
        repeat: true
        running: true
        onTriggered: {
            if (!video.drawn) video.screenOff = true;
            video.drawn = false;
            // Ask for a frame, so that a lit screen always answers.
            if (video.Window.window) video.Window.window.requestUpdate();
        }
    }
    onScreenOffChanged: {
        console.info("maze-wallpaper: lock screen video", screenOff ? "stopped, screen off" : "playing");
        if (screenOff) player.pause(); else player.play();
    }

    MediaPlayer {
        id: player
        source: video.source
        loops: MediaPlayer.Infinite
        playbackRate: video.rate > 0 ? video.rate : 1
        videoOutput: output
        Component.onCompleted: play()
        onErrorOccurred: (error, text) => console.warn("maze-wallpaper: lock screen video:", text)
    }
    VideoOutput {
        id: output
        anchors.fill: parent
        fillMode: video.fillMode === 0 ? VideoOutput.Stretch
                : video.fillMode === 1 ? VideoOutput.PreserveAspectFit
                : VideoOutput.PreserveAspectCrop
    }
}
