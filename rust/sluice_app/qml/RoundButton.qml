// SPDX-License-Identifier: GPL-3.0-or-later
// Clean's round icon toggle (a card's mutes): light glass with a hairline silver edge; muted, filled in its tone with a
// slash. The icon is a headphone (Listen) or a broadcast wave (Broadcast), drawn.
import QtQuick
import Sluice

Item {
    id: root
    property color tone: Theme.listen
    property bool checked: false
    property string icon: "headphones"
    property string name: ""
    signal clicked()
    implicitWidth: 34
    implicitHeight: 34
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: root.name
    Accessible.checkable: true
    Accessible.checked: root.checked
    Keys.onSpacePressed: clicked()
    Canvas {
        id: c
        anchors.fill: parent
        onPaint: {
            var g = getContext("2d"); g.reset()
            var s = Math.min(width, height) - 2, x = (width - s) / 2, y = (height - s) / 2
            var cx = width / 2, cy = height / 2, r = s / 2
            g.beginPath(); g.arc(cx, cy, r, 0, 2 * Math.PI)
            if (root.checked) {
                var lin = g.createLinearGradient(0, y, 0, y + s)
                lin.addColorStop(0, Qt.lighter(root.tone, 1.25)); lin.addColorStop(1, root.tone)
                g.fillStyle = lin
            } else {
                g.fillStyle = mouse.containsMouse ? "#40ffffff" : "#2effffff"
            }
            g.fill()
            // the hairline silver edge (0.15.0-beta.16)
            var cg = g.createConicalGradient(cx, cy, Math.PI / 4)
            var stops = [[0, 245], [0.15, 150], [0.3, 230], [0.5, 120], [0.7, 235], [0.85, 140], [1, 245]]
            for (var i = 0; i < stops.length; i++) { var v = stops[i][1] / 255; cg.addColorStop(stops[i][0], Qt.rgba(v, v + 0.012, v + 0.03, 0.75)) }
            g.beginPath(); g.arc(cx, cy, r - 0.6, 0, 2 * Math.PI); g.lineWidth = 1.2; g.strokeStyle = cg; g.stroke()
            var ink = root.checked ? "#ffffff" : Theme.text
            g.strokeStyle = ink; g.fillStyle = ink; g.lineWidth = 1.8; g.lineCap = "round"
            if (root.icon === "headphones") {
                g.beginPath(); g.arc(cx, cy + 1, 6, Math.PI, 2 * Math.PI); g.stroke()
                g.fillRect(cx - 7.5, cy + 1, 3, 5); g.fillRect(cx + 4.5, cy + 1, 3, 5)
            } else {
                g.beginPath(); g.arc(cx, cy, 1.6, 0, 2 * Math.PI); g.fill()
                g.beginPath(); g.arc(cx, cy, 4.5, -0.8, 0.8); g.stroke()
                g.beginPath(); g.arc(cx, cy, 4.5, Math.PI - 0.8, Math.PI + 0.8); g.stroke()
                g.beginPath(); g.arc(cx, cy, 7.5, -0.7, 0.7); g.stroke()
                g.beginPath(); g.arc(cx, cy, 7.5, Math.PI - 0.7, Math.PI + 0.7); g.stroke()
            }
            if (root.checked) {
                var inset = s * 0.29
                g.lineWidth = 2; g.beginPath(); g.moveTo(x + inset, y + s - inset); g.lineTo(x + s - inset, y + inset); g.stroke()
            }
            if (root.activeFocus) { g.setLineDash([2, 2]); g.strokeStyle = Theme.text; g.beginPath(); g.arc(cx, cy, r + 1.5, 0, 2 * Math.PI); g.stroke() }
        }
        Connections { target: root; function onCheckedChanged() { c.requestPaint() } function onActiveFocusChanged() { c.requestPaint() } }
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onContainsMouseChanged: c.requestPaint()
        onClicked: { root.forceActiveFocus(); root.clicked() }
    }
}
