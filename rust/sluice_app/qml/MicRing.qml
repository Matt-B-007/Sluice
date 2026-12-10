// SPDX-License-Identifier: GPL-3.0-or-later
// The microphone's big ring: lit by your voice, red when muted. Click to mute or unmute.
import QtQuick
import Sluice

Item {
    id: root
    property real level: 0
    property bool muted: false
    signal clicked()
    implicitWidth: 150; implicitHeight: 150
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: muted ? "Microphone muted: unmute" : "Microphone live: mute"
    Keys.onSpacePressed: clicked()
    Canvas {
        id: c
        anchors.fill: parent
        onPaint: {
            var g = getContext("2d"); g.reset()
            var cx = width / 2, cy = height / 2, r = Math.min(width, height) / 2 - 8
            var tone = root.muted ? Theme.mute : Theme.live
            g.lineWidth = Theme.clean ? 7 : 6; g.lineCap = Theme.clean ? "round" : "butt"
            g.strokeStyle = Theme.segOff; g.beginPath(); g.arc(cx, cy, r, 0, 2 * Math.PI); g.stroke()
            var lv = root.muted ? 1 : Math.max(0.02, Math.min(1, root.level))
            g.strokeStyle = tone; g.beginPath(); g.arc(cx, cy, r, -Math.PI / 2 - Math.PI * 0.75, -Math.PI / 2 - Math.PI * 0.75 + 2 * Math.PI * (root.muted ? 1 : 0.4 + 0.6 * lv)); g.stroke()
            var t = Qt.color(tone)
            g.fillStyle = Qt.rgba(t.r, t.g, t.b, 0.18); g.beginPath(); g.arc(cx, cy, r - 18, 0, 2 * Math.PI); g.fill()
        }
    }
    Text {
        anchors.centerIn: parent
        text: Theme.cased(root.muted ? "Muted" : "Live")
        color: root.muted ? Theme.muteText : Theme.live
        font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily
        font.pixelSize: Theme.px(15); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2
    }
    // (0.15.0-beta.22: drawn again only when the ring moves by a visible step, half a percent)
    property int shownStep: -1
    onLevelChanged: { var st = Math.round(Math.max(0.02, Math.min(1, level)) * 200); if (st !== shownStep) { shownStep = st; c.requestPaint() } }
    onMutedChanged: c.requestPaint()
    Connections { target: Theme; function onLookChanged() { c.requestPaint() } }
    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.clicked() }
}
