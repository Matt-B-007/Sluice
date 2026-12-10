// SPDX-License-Identifier: GPL-3.0-or-later
// One effect of the voice chain: an arc that fills with how hard it works, its name and its value, sitting in a rendered
// seat (Console) or on a raised frosted tile (Clean), with silver (Console: a lip round the arc; Clean: a bead at its end).
import QtQuick
import QtQuick.Controls
import Sluice

Item {
    id: root
    property string name: ""
    property string value: ""
    property real work: 0
    property bool on: true
    property bool muted: false
    property color tint: Theme.live
    signal clicked()
    implicitWidth: 92; implicitHeight: 86
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: name + (on ? "" : " (off)") + ": open the effects"
    Keys.onSpacePressed: clicked()
    opacity: on ? 1 : 0.42

    Image {   // the seat or the tile, a little larger than the module
        anchors.centerIn: parent
        width: parent.width * 1.16; height: parent.height * 1.16
        source: Theme.dataDir ? Theme.look_(Theme.clean ? "chain_tile_clean" : "chain_seat_console") : ""
        opacity: Theme.clean ? 0.9 : 1
        smooth: true
    }
    Canvas {
        id: c
        anchors.fill: parent
        onPaint: {
            var g = getContext("2d"); g.reset()
            var w = width, h = height
            g.beginPath()
            if (Theme.clean) {
                var r = 10
                g.moveTo(r, 0.5); g.lineTo(w - r, 0.5); g.arcTo(w - 0.5, 0.5, w - 0.5, r, r); g.lineTo(w - 0.5, h - r); g.arcTo(w - 0.5, h - 0.5, w - r, h - 0.5, r)
                g.lineTo(r, h - 0.5); g.arcTo(0.5, h - 0.5, 0.5, h - r, r); g.lineTo(0.5, r); g.arcTo(0.5, 0.5, r, 0.5, r)
            } else {
                g.moveTo(0.5, 0.5); g.lineTo(w - 0.5, 0.5); g.lineTo(w - 0.5, h - 7); g.lineTo(w - 7, h - 0.5); g.lineTo(0.5, h - 0.5)
            }
            g.closePath()
            g.fillStyle = Theme.frosted ? (mouse.containsMouse ? "#33ffffff" : "#1fffffff")
                : Theme.clean ? (mouse.containsMouse ? "#e622252c" : "#b822252c") : (mouse.containsMouse ? "#e60b0e13" : "#8c0b0e13")
            g.fill(); g.lineWidth = 1; g.strokeStyle = Theme.edge; g.stroke()
            var d = 32, cx = w / 2, cy = 6 + d / 2
            var a0 = 135 * Math.PI / 180
            g.lineCap = Theme.clean ? "round" : "butt"
            g.lineWidth = 3.2; g.strokeStyle = Qt.rgba(1, 1, 1, 0.14)
            g.beginPath(); g.arc(cx, cy, d / 2, a0, a0 + 1.5 * Math.PI); g.stroke()
            var t = root.on ? root.tint : Theme.dim
            if (root.muted) {
                g.lineWidth = 2.2; g.strokeStyle = Theme.dim; g.lineCap = "round"
                g.beginPath(); g.moveTo(cx - d / 2 + 8, cy + d / 2 - 7); g.lineTo(cx + d / 2 - 8, cy - d / 2 + 7); g.stroke()
            } else if (root.on && root.work > 0.005) {
                g.lineWidth = 3.2; g.strokeStyle = t
                g.beginPath(); g.arc(cx, cy, d / 2, a0, a0 + 1.5 * Math.PI * Math.min(1, root.work)); g.stroke()
            }
            // silver
            if (Theme.clean) {
                if (!root.muted) {
                    var ang = a0 + 1.5 * Math.PI * (root.on ? Math.min(1, root.work) : 0)
                    var bx = cx + d / 2 * Math.cos(ang), by = cy + d / 2 * Math.sin(ang), br = 3.4
                    var rg = g.createRadialGradient(bx - br * 0.35, by - br * 0.4, 0, bx - br * 0.35, by - br * 0.4, br * 1.3)
                    rg.addColorStop(0, "#ffffff"); rg.addColorStop(0.35, "#d6dae2"); rg.addColorStop(0.75, "#8a919e"); rg.addColorStop(1, "#5a606c")
                    g.beginPath(); g.arc(bx, by, br, 0, 2 * Math.PI); g.fillStyle = rg; g.fill(); g.lineWidth = 0.85; g.strokeStyle = "#1e212a"; g.stroke()
                }
            } else {
                var cg = g.createConicalGradient(cx, cy, Math.PI / 4)
                var stops = [[0, 245], [0.15, 150], [0.3, 230], [0.5, 120], [0.7, 235], [0.85, 140], [1, 245]]
                for (var i = 0; i < stops.length; i++) { var v = stops[i][1] / 255; cg.addColorStop(stops[i][0], Qt.rgba(v, v + 0.012, v + 0.03, 0.7)) }
                g.lineCap = "butt"; g.lineWidth = 1; g.strokeStyle = cg
                g.beginPath(); g.arc(cx, cy, d / 2 + 4, a0, a0 + 1.5 * Math.PI); g.stroke()
            }
            if (root.activeFocus) { g.setLineDash([2, 2]); g.strokeStyle = Theme.text; g.lineWidth = 1; g.strokeRect(2.5, 2.5, w - 5, h - 5) }
        }
    }
    Text {
        id: nameText
        y: 6 + 32 + 3
        width: parent.width - 12; x: 6
        horizontalAlignment: Text.AlignHCenter
        // a long name gets smaller to fit its module, down to about three quarters of its size, before it ends in "…"
        // (0.15.0-beta.22: "ECHO REDUC…" in a narrower window); its whole name shows when you point at it
        fontSizeMode: Text.HorizontalFit
        minimumPixelSize: Math.round(font.pixelSize * 0.74)
        elide: Text.ElideRight
        text: Theme.cased(root.name)
        color: root.on ? Theme.text : Theme.dim
        font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily
        font.pixelSize: Theme.px(Theme.clean ? 12 : 10.5); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 1
    }
    Text {
        y: nameText.y + 17
        width: parent.width - 10; x: 5
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
        text: root.muted ? "—" : Theme.cased(root.value)
        color: Theme.dim
        font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily
        font.pixelSize: Theme.px(Theme.clean ? 11 : 10)
    }
    onWorkChanged: c.requestPaint()
    onMutedChanged: c.requestPaint()
    onOnChanged: c.requestPaint()
    onActiveFocusChanged: c.requestPaint()
    Connections { target: Theme; function onLookChanged() { c.requestPaint() } }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onContainsMouseChanged: c.requestPaint(); onClicked: root.clicked() }
    ToolTip.visible: mouse.containsMouse && nameText.truncated
    ToolTip.text: root.name
    ToolTip.delay: 500
}
