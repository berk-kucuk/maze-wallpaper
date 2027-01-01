/*
    SPDX-FileCopyrightText: 2026 Berk Küçük <berkkucukk@proton.me>
    SPDX-License-Identifier: GPL-3.0-or-later

    A video on the lock screen.

    kscreenlocker crashes when a wallpaper's main file cannot be loaded, so
    this one imports nothing but QtQuick and WallpaperItem. The video is in a
    file of its own: if that fails, the still under it stays and the lock
    screen works as always.
*/
import QtQuick
import org.kde.plasma.plasmoid

WallpaperItem {
    id: root

    function fileUrl(path) {
        return path ? "file://" + String(path).split("/").map(encodeURIComponent).join("/") : "";
    }

    Rectangle {
        anchors.fill: parent
        color: "black"
    }
    Image {
        anchors.fill: parent
        asynchronous: true
        fillMode: root.configuration.FillMode
        sourceSize.width: root.width * Screen.devicePixelRatio
        sourceSize.height: root.height * Screen.devicePixelRatio
        source: root.fileUrl(root.configuration.Poster)
    }
    Loader {
        anchors.fill: parent
        Component.onCompleted: setSource("Video.qml", {
            source: root.fileUrl(root.configuration.Source),
            fillMode: root.configuration.FillMode,
            rate: root.configuration.PlaybackRate
        })
    }
}
