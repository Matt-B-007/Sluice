// SPDX-License-Identifier: GPL-3.0-or-later
// The live bar's window on Wayland (0.16.0-beta.18): on the layer above everything, a full-screen game too, which only the
// desktop's own module can ask for (org.kde.layershell, a part of KDE Plasma). Loaded at run time: without it there is no bar.
import QtQuick
import QtQuick.Window
import org.kde.layershell as LayerShell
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
    flags: Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus
    width: 260; height: 34
    readonly property int wide: body.item ? body.item.width : 260
    readonly property int high: body.item ? body.item.height : 34

    // where it is: its middle stays where you put it when it grows
    property real midX: at[0] * Screen.width
    property real topY: at[1] < 0 ? 10 : at[1] * Screen.height
    LayerShell.Window.layer: LayerShell.Window.LayerOverlay
    LayerShell.Window.anchors: LayerShell.Window.AnchorTop | LayerShell.Window.AnchorLeft
    LayerShell.Window.keyboardInteractivity: LayerShell.Window.KeyboardInteractivityNone
    LayerShell.Window.scope: "sluice-live-bar"
    LayerShell.Window.margins.left: Math.round(Math.max(0, Math.min(Screen.width - wide, midX - wide / 2)))
    LayerShell.Window.margins.top: Math.round(Math.max(0, Math.min(Screen.height - high, topY)))

    // Its size: both at once, and again if the desktop answered with the size before (one after the other, the first answer undid the
    // second). And a new place or size counts from the next picture on, but with nothing playing there was none: drawn until it is there.
    property int tries: 0
    function fit() { if ((width !== wide || height !== high) && tries > 0) { tries--; setGeometry(x, y, wide, high) } }
    onWideChanged: { tries = 8; again.restart() }
    onHighChanged: { tries = 8; again.restart() }
    onMidXChanged: again.restart()
    onTopYChanged: again.restart()
    Timer { id: again; property int left: 0; interval: 20; repeat: true; onRunningChanged: left = 6; onTriggered: { root.fit(); root.update(); if (--left <= 0) stop() } }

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
                root.midX = Math.max(wide / 2, Math.min(Screen.width - wide / 2, root.midX + dx))
                root.topY = Math.max(0, Math.min(Screen.height - high, root.topY + dy))
            }
            onDropped: root.placed(root.midX / Screen.width, root.topY / Screen.height)
            onOpened: root.opened()
        }
    }
}
