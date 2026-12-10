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
            if (root.checked) {
                // (Clean: a choice in white is a raised light pill, as the Show switch's chosen one)
                g.fillStyle = Theme.clean && root.tone === Theme.text ? "#59ffffff" : root.tone
                g.fill()
            } else if (Theme.clean) {
                g.fillStyle = hover ? "#40ffffff" : "#26ffffff"
                g.fill()
                g.strokeStyle = "#33ffffff"; g.lineWidth = 1; g.stroke()
            } else {
                g.fillStyle = hover ? "#14ffffff" : "transparent"
                g.fill()
                g.strokeStyle = root.tone === Theme.text ? (hover ? Theme.accent : Theme.edgeHi) : root.tone
                g.lineWidth = 1; g.stroke()
            }
            if (root.activeFocus) {
                g.setLineDash([2, 2]); g.strokeStyle = Theme.clean ? Theme.text : Theme.accent; g.stroke()
            }
        }
        Connections { target: Theme; function onLookChanged() { shape.requestPaint() } }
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
        color: root.checked ? (Theme.clean ? "#ffffff" : "#0b0e13") : (root.tone === Theme.text || (Theme.clean && root.height > 30) ? Theme.text : root.tone)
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
