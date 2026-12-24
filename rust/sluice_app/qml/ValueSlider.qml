// SPDX-License-Identifier: GPL-3.0-or-later
// A setting's slider with its number on the right (Fine-tune my voice); double-click the number and type it.
import QtQuick
import Sluice

Item {
    id: root
    property real from: 0
    property real to: 1
    property real value: 0
    property real stepSize: 1
    property string unit: ""
    property int decimals: 0
    property bool centred: false
    property bool dimmed: false
    property var words: null                // (a value shown its own way: "2.5 : 1")
    property var mixer: null
    property string name: ""
    readonly property real numberWidth: 72
    signal moved(real value)
    implicitWidth: 260; implicitHeight: 24
    function text(v) { return words ? words(v) : (v < 0 ? "−" : (centred && v > 0 ? "+" : "")) + Math.abs(v).toFixed(decimals) + (unit ? " " + unit : "") }
    PlainSlider {
        id: slider
        width: parent.width - root.numberWidth - 8; height: parent.height
        from: root.from; to: root.to; value: root.value; stepSize: root.stepSize; centred: root.centred; dimmed: root.dimmed; mixer: root.mixer
        home: root.value
        onMoved: function(v) { root.moved(v) }
        Accessible.name: root.name
        Accessible.description: valueText.text
    }
    Words {
        id: valueText
        visible: !typing.visible
        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
        width: root.numberWidth; horizontalAlignment: Text.AlignRight
        text: root.text(slider.shown); color: root.dimmed ? Theme.faint : Theme.text
        MouseArea { anchors.fill: parent; cursorShape: Qt.IBeamCursor; onDoubleClicked: { typing.text = root.value.toFixed(root.decimals); typing.visible = true; typing.selectAll(); typing.forceActiveFocus() } }
    }
    TextInput {
        id: typing
        visible: false
        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
        width: root.numberWidth; horizontalAlignment: TextInput.AlignRight
        color: Theme.text; selectionColor: Theme.stream; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        onAccepted: { var v = parseFloat(text.replace("−", "-")); if (!isNaN(v)) root.moved(slider.snap(v)); visible = false; slider.forceActiveFocus() }
        onActiveFocusChanged: if (!activeFocus) visible = false
        Keys.onEscapePressed: { visible = false; slider.forceActiveFocus() }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.text }
    }
}
