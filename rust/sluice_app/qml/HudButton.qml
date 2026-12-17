// SPDX-License-Identifier: GPL-3.0-or-later
// A button in either look: Console's cut-corner outline in its tone (filled when checked), Clean's glass pill.
import QtQuick
import Sluice

Item {
    id: root
    property string text: ""
    property color tone: Theme.text
    property bool checkable: false
    property bool checked: false
    property bool accent: false
    signal clicked()
    // (the words' width is measured on its own, not from the label, whose width depends on the button's: that was a
    // binding loop, 0.15.0-beta.21)
    implicitWidth: Math.max(measure.advanceWidth + label.font.letterSpacing * label.text.length + 30, 44)
    TextMetrics { id: measure; font: label.font; text: label.text }
    implicitHeight: 32
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: root.text
    Accessible.checkable: root.checkable
    Accessible.checked: root.checked
    Keys.onSpacePressed: activate()
    Keys.onReturnPressed: activate()
    function activate() { clicked() }  // (the owner changes `checked`, from the mixer)
    readonly property bool hovered: mouse.containsMouse   // (for a tooltip, 0.15.0-beta.21)

    Canvas {
        id: shape
        anchors.fill: parent
        property bool hover: mouse.containsMouse
        onHoverChanged: requestPaint()
        onPaint: {
            var g = getContext("2d"); g.reset()
            var w = width, h = height
            g.beginPath()
            if (Theme.clean) {
                var r = Math.min(h / 2, 12)
                g.moveTo(r, 0.5); g.lineTo(w - r, 0.5); g.arcTo(w - 0.5, 0.5, w - 0.5, r, r); g.lineTo(w - 0.5, h - r)
                g.arcTo(w - 0.5, h - 0.5, w - r, h - 0.5, r); g.lineTo(r, h - 0.5); g.arcTo(0.5, h - 0.5, 0.5, h - r, r)
                g.lineTo(0.5, r); g.arcTo(0.5, 0.5, r, 0.5, r)
            } else {
                var c = 7
                g.moveTo(0.5, 0.5); g.lineTo(w - 0.5, 0.5); g.lineTo(w - 0.5, h - c); g.lineTo(w - c, h - 0.5); g.lineTo(0.5, h - 0.5)
            }
            g.closePath()
            // (0.15.0-beta.24) each look's buttons are lit from above: a gradient, a bright top edge, and in a colour a tint
            var plain = root.tone === Theme.text
            var tc = Qt.color(root.tone)
            function tint(a) { return "rgba(" + Math.round(tc.r * 255) + "," + Math.round(tc.g * 255) + "," + Math.round(tc.b * 255) + "," + a + ")" }
            var fill = g.createLinearGradient(0, 0, 0, h)
            if (root.checked) {
                if (!Theme.clean && plain) {
                    // (Console: the chosen one of a set glows in the accent colour)
                    var ac = Qt.color(Theme.accent)
                    fill.addColorStop(0, Qt.rgba(ac.r, ac.g, ac.b, 0.34)); fill.addColorStop(1, Qt.rgba(ac.r, ac.g, ac.b, 0.14))
                    g.fillStyle = fill; g.fill(); g.strokeStyle = Theme.accent; g.lineWidth = 1; g.stroke()
                } else if (Theme.clean && plain) {
                    // (Glass: nearly solid, so the chosen one stands out over any picture; 0.15.0-beta.29, it was half see-through
                    // and the dark words on it were hard to read)
                    fill.addColorStop(0, Theme.frosted ? "rgba(255,255,255,0.94)" : "#f4f5f8")
                    fill.addColorStop(1, Theme.frosted ? "rgba(255,255,255,0.80)" : "#d9dbe2")
                } else {
                    fill.addColorStop(0, Qt.lighter(root.tone, 1.12)); fill.addColorStop(1, Qt.darker(root.tone, 1.15))
                }
                g.fillStyle = fill; g.fill()
                g.beginPath(); g.moveTo(Theme.clean ? Math.min(h / 2, 12) : 1, 1); g.lineTo(w - (Theme.clean ? Math.min(h / 2, 12) : 1), 1)
                g.strokeStyle = "rgba(255,255,255,0.4)"; g.lineWidth = 1; g.stroke()
            } else if (Theme.frosted) {
                fill.addColorStop(0, hover ? "rgba(255,255,255,0.3)" : "rgba(255,255,255,0.22)")
                fill.addColorStop(1, hover ? "rgba(255,255,255,0.12)" : "rgba(255,255,255,0.07)")
                g.fillStyle = fill; g.fill()
                g.strokeStyle = plain ? "rgba(255,255,255,0.18)" : tint(0.7); g.lineWidth = 1; g.stroke()
                g.beginPath(); g.moveTo(Math.min(h / 2, 12), 1); g.lineTo(w - Math.min(h / 2, 12), 1)
                g.strokeStyle = "rgba(255,255,255,0.45)"; g.stroke()
            } else if (Theme.clean) {
                fill.addColorStop(0, plain ? (hover ? "#454a55" : "#3b3f49") : tint(hover ? 0.3 : 0.2))
                fill.addColorStop(1, plain ? (hover ? "#393d47" : "#30333c") : tint(hover ? 0.18 : 0.1))
                g.fillStyle = fill; g.fill()
                g.strokeStyle = plain ? "rgba(255,255,255,0.05)" : tint(0.55); g.lineWidth = 1; g.stroke()
                g.beginPath(); g.moveTo(Math.min(h / 2, 12), 1); g.lineTo(w - Math.min(h / 2, 12), 1)
                g.strokeStyle = "rgba(255,255,255,0.12)"; g.stroke()
            } else {
                fill.addColorStop(0, plain ? (hover ? "#1e2735" : "#18202b") : tint(hover ? 0.16 : 0.1))
                fill.addColorStop(1, plain ? (hover ? "#111823" : "#0d1219") : tint(hover ? 0.06 : 0.02))
                g.fillStyle = fill; g.fill()
                g.strokeStyle = plain ? (hover ? Theme.accent : "#2e3b4d") : root.tone
                g.lineWidth = 1; g.stroke()
                g.beginPath(); g.moveTo(1.5, 1.5); g.lineTo(w - 1.5, 1.5)
                g.strokeStyle = plain ? "#4a5d76" : tint(0.55); g.stroke()
            }
            if (root.activeFocus) {
                g.setLineDash([2, 2]); g.strokeStyle = Theme.clean ? Theme.text : Theme.accent; g.stroke()
            }
        }
        Connections { target: Theme; function onLookChanged() { shape.requestPaint() } function onGlassChanged() { shape.requestPaint() } }
        Connections { target: root; function onCheckedChanged() { shape.requestPaint() } function onActiveFocusChanged() { shape.requestPaint() } }
        onWidthChanged: requestPaint()
    }
    Text {
        id: label
        anchors.centerIn: parent
        // (a button made narrower than its words shortens them with "…"; at its own width nothing is cut)
        readonly property real natural: measure.advanceWidth + font.letterSpacing * text.length + 2
        readonly property bool squeezed: root.width < natural + 18
        width: squeezed ? root.width - 16 : natural
        elide: squeezed ? Text.ElideRight : Text.ElideNone
        text: Theme.cased(root.text)
        color: root.checked ? (Theme.clean ? (root.tone === Theme.text ? "#15171c" : "#ffffff") : (root.tone === Theme.text ? Theme.text : "#0b0e13")) : (root.tone === Theme.text || (Theme.clean && root.height > 30) ? Theme.text : root.tone)
        font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily
        font.pixelSize: Theme.px(Theme.clean ? 12 : 11.5)
        font.weight: Font.DemiBold
        font.letterSpacing: Theme.clean ? 0 : 1.6
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: { root.forceActiveFocus(); root.activate() }
    }
}
