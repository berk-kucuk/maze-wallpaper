/*
    SPDX-FileCopyrightText: 2026 Berk Küçük <berkkucukk@proton.me>
    SPDX-License-Identifier: GPL-3.0-or-later

    The pet on the desktop. It only draws what `pet` (app.py) says and passes
    the mouse back; what the pet does is decided in brain.py.
*/
import QtQuick
import QtQuick.Window
import org.kde.layershell as LayerShell

Window {
    id: win
    title: "Maze Pet"
    color: "transparent"
    visible: false
    width: 640
    height: 480

    // The screen, set by app.py. Qt's own Window.screen is not enough: a new
    // window starts at 0,0, and Qt then moves it to whichever screen is there.
    property var target: null
    LayerShell.Window.screen: target
    LayerShell.Window.scope: "maze-pet"
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorBottom
                               | LayerShell.Window.AnchorLeft | LayerShell.Window.AnchorRight
    // Under the windows but over the desktop and its icons, or over them all.
    LayerShell.Window.layer: pet.raised || pet.menuOpen ? LayerShell.Window.LayerTop
                                                        : LayerShell.Window.LayerBottom
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    // The whole screen, panels included: the pet stands on them by itself.
    LayerShell.Window.exclusionZone: -1

    // A new layer takes effect with the next frame, so make sure there is one
    // even when the pet itself is not moving.
    Rectangle {
        width: 1; height: 1
        color: pet.raised || pet.menuOpen ? "#01000000" : "#02000000"
    }

    // Read through a language-dependent expression, so texts follow a change.
    function tr(key) { return pet.language_ ? pet.t(key) : ""; }

    MouseArea {
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
        enabled: !pet.menuOpen
        onPressed: mouse => {
            if (mouse.button === Qt.RightButton) pet.openMenu(mouse.x, mouse.y);
            else pet.press(mouse.x, mouse.y);
        }
        onPositionChanged: mouse => {
            if (pressedButtons & Qt.LeftButton) pet.drag(mouse.x, mouse.y);
            else pet.hover(mouse.x, mouse.y);
        }
        onReleased: mouse => { if (mouse.button === Qt.LeftButton) pet.release(mouse.x, mouse.y); }
        onCanceled: pet.release(mouseX, mouseY)
    }

    Item {
        anchors.fill: parent
        visible: pet.shown

        // Mino's yarn, from its hands to the ball.
        Rectangle {
            readonly property var s: pet.string
            readonly property real dx: s.length ? s[2] - s[0] : 0
            readonly property real dy: s.length ? s[3] - s[1] : 0
            visible: s.length > 0
            x: s.length ? s[0] : 0
            y: s.length ? s[1] - height / 2 : 0
            width: Math.sqrt(dx * dx + dy * dy)
            height: Math.max(1, Math.round(pet.size * 0.7))
            transformOrigin: Item.Left
            rotation: Math.atan2(dy, dx) * 180 / Math.PI
            color: "#e08a4a"
            antialiasing: true
        }

        component Prop: Image {
            property var thing: ({ name: "", x: 0, y: 0 })
            readonly property var box: pet.props[thing.name] || [0, 0]
            visible: thing.name !== ""
            source: visible ? "image://pet/prop/" + thing.name + "/0/" + pet.pixels : ""
            width: box[0] * pet.size
            height: box[1] * pet.size
            x: thing.x - width / 2
            y: thing.y - height + pet.size
            mirror: thing.flip === true
            opacity: thing.o ?? 1
            smooth: false
        }

        Repeater {
            // By count, so that a rolling ball moves its picture instead of
            // getting a new one every frame.
            model: pet.thingCount
            Prop {
                required property int index
                thing: pet.things[index] || { name: "", x: 0, y: 0 }
            }
        }

        Item { id: shadows; anchors.fill: parent }     // behind the pet

        // Behind a window only the part beyond its edge is drawn. A window
        // cannot really be in front of the pet and behind it at once.
        Item {
            readonly property var c: pet.clipped
            clip: c.length > 0
            x: clip ? c[0] : 0
            y: clip ? c[1] : 0
            width: clip ? c[2] : win.width
            height: clip ? c[3] : win.height

            Image {
                source: pet.source
                width: 44 * pet.size
                height: 44 * pet.size
                x: pet.px - width / 2 - parent.x
                y: pet.py - height + pet.size - parent.y
                mirror: pet.flip
                opacity: pet.opacity
                smooth: false
            }
        }

        // In its hands, or between it and you.
        Repeater {
            model: pet.frontCount
            Prop {
                required property int index
                thing: pet.fronts[index] || { name: "", x: 0, y: 0 }
            }
        }

        Item { id: effects; anchors.fill: parent }

        // ── speech ──────────────────────────────────────────────────────────
        Rectangle {
            visible: pet.bubble !== ""
            width: say.implicitWidth + 24
            height: say.implicitHeight + 14
            x: Math.max(8, Math.min(win.width - width - 8, pet.px - width / 2))
            y: Math.max(8, Math.min(win.height - height - 8, pet.py - 38 * pet.size - height))
            radius: 10
            color: "#111111"
            border.color: "#3a3a3a"
            Text {
                id: say
                anchors.centerIn: parent
                text: pet.bubble
                color: "#f0f0f0"
                font.pixelSize: 14
                font.bold: true
            }
        }
    }

    Component {
        id: puff
        Image {
            id: p
            property string kind
            // Shade's shadow stays where it was left.
            readonly property bool still: kind === "shadow"
            property real driftX: still ? 0 : (Math.random() - 0.5) * 26
            opacity: still ? 0.45 : 1
            readonly property var box: pet.props[kind] || [0, 0]
            source: "image://pet/prop/" + kind + "/0/" + pet.pixels
            width: box[0] * pet.size
            height: box[1] * pet.size
            smooth: false
            ParallelAnimation {
                running: true
                NumberAnimation { target: p; property: "y"; to: p.y + ({ dust: -10, spark: 6, shadow: 0 }[p.kind] ?? -46); duration: 1000; easing.type: Easing.OutQuad }
                NumberAnimation { target: p; property: "x"; to: p.x + p.driftX; duration: 1000 }
                SequentialAnimation {
                    PauseAnimation { duration: p.still ? 0 : ["dust", "spark"].includes(p.kind) ? 100 : 550 }
                    NumberAnimation { target: p; property: "opacity"; to: 0; duration: 420 }
                }
                onFinished: p.destroy()
            }
        }
    }
    Connections {
        target: pet
        function onEffect(kind, x, y) {
            const o = puff.createObject(kind === "shadow" ? shadows : effects, { kind: kind, mirror: kind === "shadow" && pet.flip });
            o.x = x - o.width / 2;
            o.y = y - o.height / 2;
        }
    }

    // ── the right-click menu ────────────────────────────────────────────────
    MouseArea {
        anchors.fill: parent
        visible: pet.menuOpen
        acceptedButtons: Qt.AllButtons
        onPressed: pet.closeMenu()

        Rectangle {
            id: menu
            width: 236
            height: column.implicitHeight + 16
            // Set once, on opening: the menu stays put whatever the pet does.
            function place() {
                const beside = pet.px + 24 * pet.size;
                x = beside + width + 8 < win.width ? beside : Math.max(8, pet.px - 24 * pet.size - width);
                y = Math.max(8, Math.min(win.height - height - 8, pet.py - height));
            }
            Connections {
                target: pet
                function onMenu_changed() { if (pet.menuOpen) menu.place(); }
            }
            radius: 12
            color: "#111111"
            border.color: "#2e2e2e"

            MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }   // clicks inside stay inside

            Column {
                id: column
                x: 8; y: 8
                width: parent.width - 16
                spacing: 1

                component Entry: Rectangle {
                    property string cmd
                    property string label
                    property string mark: ""
                    width: column.width
                    height: 31
                    radius: 7
                    color: area.containsMouse ? "#262626" : "transparent"
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        x: 12
                        text: parent.label
                        color: "#f0f0f0"
                        font.pixelSize: 13
                    }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.right: parent.right
                        anchors.rightMargin: 12
                        text: parent.mark
                        color: "#00e676"
                        font.pixelSize: 13
                    }
                    MouseArea {
                        id: area
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: pet.command(parent.cmd)
                    }
                }
                component Line: Item {
                    width: column.width
                    height: 11
                    Rectangle { anchors.centerIn: parent; width: parent.width - 16; height: 1; color: "#2a2a2a" }
                }

                Entry { cmd: "tag"; label: win.tr("pet_menu_tag"); visible: !pet.stern }
                Entry { cmd: "hide"; label: win.tr("pet_menu_hide"); visible: !pet.stern }
                Entry { cmd: "ball"; label: win.tr("pet_menu_ball"); mark: pet.ballOut ? "✓" : ""; visible: !pet.stern }
                Entry { cmd: "trial"; label: pet.stern ? win.tr("pet_menu_trial_" + pet.character) : ""; visible: pet.stern }
                Entry { cmd: "vigil"; label: win.tr("pet_menu_vigil"); visible: pet.stern }
                Line {}
                Entry { cmd: "feed"; label: win.tr("pet_menu_feed") }
                Entry { cmd: "trick"; label: win.tr("pet_menu_trick") }
                Entry { cmd: "dance"; label: win.tr("pet_menu_dance"); visible: !pet.stern }
                Entry { cmd: "provoke"; label: win.tr("pet_menu_provoke"); visible: pet.stern }
                Entry { cmd: "nap"; label: win.tr("pet_menu_nap") }
                Line {}
                Grid {
                    x: 6
                    columns: 3
                    spacing: 4
                    Repeater {
                        model: ["penguin", "robot", "mino", "minotaur", "shade", "echo"]
                        Rectangle {
                            required property string modelData
                            width: 66; height: 54
                            radius: 8
                            color: face.containsMouse ? "#262626" : "transparent"
                            border.color: pet.character === modelData ? "#f0f0f0" : "transparent"
                            Image {
                                anchors.centerIn: parent
                                width: 44; height: 44
                                source: "image://pet/" + parent.modelData + "/idle/0/2"
                            }
                            MouseArea {
                                id: face
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: pet.command(parent.modelData)
                            }
                        }
                    }
                }
                Line {}
                Entry { cmd: "above"; label: win.tr("pet_menu_above"); mark: pet.above ? "✓" : "" }
                Entry { cmd: "screen"; label: win.tr("pet_menu_screen"); visible: pet.severalScreens }
                Entry { cmd: "settings"; label: win.tr("pet_menu_settings") }
                Entry { cmd: "away"; label: win.tr("pet_menu_away") }
            }
        }
    }
}
