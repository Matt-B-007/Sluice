// SPDX-License-Identifier: GPL-3.0-or-later
// A setting's slider (0.16.0-beta.1, Voice › Advanced): a thin line with a round handle, the value on the right.
// Drag it, click on the line, use the wheel or the arrow keys, or double-click the value and type it. While it is held
// the mixer holds the save until it is let go, as the level circles do.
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
    property bool centred: false            // filled from the middle (a value that can go either way)
    property bool dimmed: false
    property var mixer: null
    property string name: ""
    signal moved(real value)
    property real held: NaN
    readonly property real shown: isNaN(held) ? value : held
    implicitWidth: 260; implicitHeight: 24
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Accessible.name: name
    Accessible.description: valueText.text
    opacity: dimmed ? 0.45 : 1
    function frac(v) { return to === from ? 0 : Math.max(0, Math.min(1, (v - from) / (to - from))) }
    function snap(v) { v = Math.max(from, Math.min(to, v)); return Math.round(v / stepSize) * stepSize }
    function text(v) { return (v < 0 ? "−" : (centred && v > 0 ? "+" : "")) + Math.abs(v).toFixed(decimals) + (unit ? " " + unit : "") }
    function set(v, hold) {
        v = snap(v)
        if (hold) { if (isNaN(held) && mixer) mixer.hold(true); held = v }
        moved(v)
    }
    function release() { if (!isNaN(held)) { if (mixer) mixer.hold(false); held = NaN } }
    Component.onDestruction: release()
    Item {
        id: track
        x: 0; width: parent.width - 84
        anchors.verticalCenter: parent.verticalCenter
        height: 14
        Rectangle { anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 3; radius: 1.5; color: "#1fd4eef6" }
        Rectangle {
            anchors.verticalCenter: parent.verticalCenter
            readonly property real a: root.centred ? Math.min(0.5, root.frac(root.shown)) : 0
            readonly property real b: root.centred ? Math.max(0.5, root.frac(root.shown)) : root.frac(root.shown)
            x: parent.width * a; width: parent.width * (b - a); height: 3; radius: 1.5; color: Theme.you
        }
        Rectangle { visible: root.centred; x: parent.width / 2; anchors.verticalCenter: parent.verticalCenter; width: 1; height: 9; color: Theme.dim }
        Rectangle {
            x: parent.width * root.frac(root.shown) - 6; anchors.verticalCenter: parent.verticalCenter
            width: 12; height: 12; radius: 6; color: Theme.you
            border.color: root.activeFocus ? Theme.stream : "transparent"
        }
        MouseArea {
            anchors.fill: parent; anchors.margins: -6
            preventStealing: true
            cursorShape: Qt.PointingHandCursor
            function at(x) { return root.from + (root.to - root.from) * Math.max(0, Math.min(1, (x - 6) / track.width)) }
            onPressed: function(e) { root.forceActiveFocus(); root.set(at(e.x), true) }
            onPositionChanged: function(e) { if (pressed) root.set(at(e.x), true) }
            onReleased: root.release()
            onCanceled: root.release()
            // (0.16.0-beta.2) the wheel moves a slider only once it is chosen (clicked or Tabbed to); otherwise it scrolls
            // the panel: scrolling down Voice › Advanced changed whichever slider passed under the pointer
            onWheel: function(w) {
                if (!root.activeFocus) { w.accepted = false; return }
                w.accepted = true; root.set(root.value + (w.angleDelta.y > 0 ? 1 : -1) * root.stepSize, false)
            }
        }
    }
    Text {
        id: valueText
        visible: !typing.visible
        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
        width: 72; horizontalAlignment: Text.AlignRight
        text: root.text(root.shown)
        color: Theme.you; font.family: Theme.monoFamily; font.pixelSize: Theme.px(12)
        MouseArea { anchors.fill: parent; onDoubleClicked: { typing.text = root.shown.toFixed(root.decimals); typing.visible = true; typing.selectAll(); typing.forceActiveFocus() } }
    }
    TextInput {
        id: typing
        visible: false
        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
        width: 72; horizontalAlignment: TextInput.AlignRight
        color: Theme.you; selectionColor: Theme.stream; font.family: Theme.monoFamily; font.pixelSize: Theme.px(12)
        onAccepted: { var v = parseFloat(text.replace("−", "-")); if (!isNaN(v)) root.set(v, false); visible = false; root.forceActiveFocus() }
        onActiveFocusChanged: if (!activeFocus) visible = false
        Keys.onEscapePressed: { visible = false; root.forceActiveFocus() }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.you }
    }
    Keys.onLeftPressed: set(value - stepSize, false)
    Keys.onRightPressed: set(value + stepSize, false)
}
