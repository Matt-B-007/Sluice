// SPDX-License-Identifier: GPL-3.0-or-later
// The live bar's window on X11 (0.16.0-beta.18), where a window may say itself where it stands and that it stays on top. (On Wayland:
// LiveBar.qml.)
import QtQuick
import QtQuick.Window
import Sluice

Window {
    id: root
    property var win: null
    property var at: [0.5, -1]              // its middle, and its top, as parts of the screen (below 0: near the top)
    signal placed(real x, real y)
    signal opened()
    visible: false
    color: "transparent"
    title: "Sluice live bar"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
    width: body.item ? body.item.width : 200; height: body.item ? body.item.height : 34

    property real midX: at[0] * Screen.width
    property real topY: at[1] < 0 ? 10 : at[1] * Screen.height
    x: Screen.virtualX + Math.round(Math.max(0, Math.min(Screen.width - width, midX - width / 2)))
    y: Screen.virtualY + Math.round(Math.max(0, Math.min(Screen.height - height, topY)))

    // (the mouse is told from the window's own corner, which moves with it: one step, then wait until it is there)
    Timer { id: settle; interval: 40 }
    Loader {
        id: body
        active: root.win !== null
        sourceComponent: LiveBarBody {
            win: root.win
            onDragged: function(dx, dy) {
                if (settle.running) return
                settle.restart()
                root.midX = Math.max(width / 2, Math.min(Screen.width - width / 2, root.midX + dx))
                root.topY = Math.max(0, Math.min(Screen.height - height, root.topY + dy))
            }
            onDropped: root.placed(root.midX / Screen.width, root.topY / Screen.height)
            onOpened: root.opened()
        }
    }
}
