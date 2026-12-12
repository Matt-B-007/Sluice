// SPDX-License-Identifier: GPL-3.0-or-later
// Settings › Look: one look as a small picture of itself (0.15.0-beta.24): two panels and a dial, drawn as that look draws
// them, with its name under it. Drawn once.
import QtQuick
import Sluice

Item {
    id: root
    property string look: "console"
    property bool frosted: false
    property string name: ""
    property string note: ""
    property string backdrop: ""     // (Glass: the picture behind)
    property bool chosen: false
    signal picked()
    width: 196; height: 160
    activeFocusOnTab: true
    Accessible.role: Accessible.RadioButton
    Accessible.name: "Look: " + name
    Accessible.checked: chosen
    Keys.onSpacePressed: picked()
    Keys.onReturnPressed: picked()

    Canvas {
        id: pic
        width: parent.width; height: 110
        Component.onCompleted: if (root.frosted && root.backdrop) loadImage(root.backdrop)
        onImageLoaded: requestPaint()
        onPaint: {
            var g = getContext("2d"); g.reset()
            var w = width, h = height, clean = root.look === "clean"
            function box(x, y, bw, bh, r) {
                g.beginPath()
                if (clean) {
                    g.moveTo(x + r, y); g.lineTo(x + bw - r, y); g.arcTo(x + bw, y, x + bw, y + r, r); g.lineTo(x + bw, y + bh - r)
                    g.arcTo(x + bw, y + bh, x + bw - r, y + bh, r); g.lineTo(x + r, y + bh); g.arcTo(x, y + bh, x, y + bh - r, r)
                    g.lineTo(x, y + r); g.arcTo(x, y, x + r, y, r)
                } else {
                    g.moveTo(x, y); g.lineTo(x + bw, y); g.lineTo(x + bw, y + bh - 6); g.lineTo(x + bw - 6, y + bh); g.lineTo(x, y + bh)
                }
                g.closePath()
            }
            // the background
            if (root.frosted && root.backdrop && isImageLoaded(root.backdrop)) g.drawImage(root.backdrop, 0, 0, w, h)
            else { g.fillStyle = clean ? "#17191e" : "#07090c"; g.fillRect(0, 0, w, h) }
            // two panels
            var panels = [[10, 12, 108, 86], [126, 12, 60, 86]]
            for (var i = 0; i < panels.length; i++) {
                var p = panels[i]
                var fill = g.createLinearGradient(0, p[1], 0, p[1] + p[3])
                if (root.frosted) { fill.addColorStop(0, "rgba(255,255,255,0.22)"); fill.addColorStop(1, "rgba(20,24,34,0.45)") }
                else if (clean) { fill.addColorStop(0, "#2c3039"); fill.addColorStop(1, "#1f2229") }
                else { fill.addColorStop(0, "#131a25"); fill.addColorStop(1, "#090d12") }
                box(p[0], p[1], p[2], p[3], 9); g.fillStyle = fill; g.fill()
                g.lineWidth = 1; g.strokeStyle = root.frosted ? "rgba(255,255,255,0.45)" : clean ? "rgba(255,255,255,0.08)" : "#2a3748"; g.stroke()
                if (!clean) { g.fillStyle = i ? "#ff9f43" : "#5aa2f5"; g.fillRect(p[0] + 6, p[1] - 1, 16, 2) }
            }
            // a dial in the first panel, a button in the second
            var cx = 64, cy = 56, r = 22
            g.lineCap = clean ? "round" : "butt"
            g.lineWidth = clean ? 5 : 4
            g.strokeStyle = clean ? "rgba(255,255,255,0.12)" : "#1a2029"
            g.beginPath(); g.arc(cx, cy, r, Math.PI * 0.75, Math.PI * 2.25); g.stroke()
            g.strokeStyle = clean ? "#0a84ff" : "#5aa2f5"
            if (!clean) g.setLineDash([2.2, 1.4])
            g.beginPath(); g.arc(cx, cy, r, Math.PI * 0.75, Math.PI * 1.85); g.stroke()
            g.setLineDash([])
            g.fillStyle = "#eef2f7"; g.font = (clean ? "600 " : "700 ") + "10px sans-serif"; g.textAlign = "center"
            g.fillText(clean ? "100%" : "100%", cx, cy + 4)
            box(134, 70, 44, 16, 8)
            g.fillStyle = clean ? (root.frosted ? "rgba(255,255,255,0.3)" : "#3b3f49") : "#18202b"; g.fill()
            g.strokeStyle = clean ? "rgba(255,255,255,0.1)" : "#ff9f43"; g.stroke()
        }
    }
    Rectangle {   // the chosen one is outlined
        width: pic.width; height: pic.height
        color: "transparent"
        radius: Theme.clean ? 10 : 0
        border.width: root.chosen ? 2 : 1
        border.color: root.chosen ? Theme.accent : (mouse.containsMouse || root.activeFocus ? Theme.edgeHi : Theme.edge)
    }
    Row {
        y: pic.height + 10
        spacing: 8
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            width: 10; height: 10; radius: 5
            color: root.chosen ? Theme.accent : "transparent"
            border.color: root.chosen ? Theme.accent : Theme.faint
        }
        Text { text: root.name; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(14); font.weight: Font.DemiBold }
    }
    Text {
        y: pic.height + 30; width: parent.width
        text: root.note; elide: Text.ElideRight
        color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
    }
    MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.picked() }
}
