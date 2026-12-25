// SPDX-License-Identifier: GPL-3.0-or-later
// A setting's slider without its number (0.16.0-beta.10): drag it, click on it, double-click to put it back, or use the arrow keys.
// The wheel moves it only once it is chosen; otherwise it scrolls the panel (0.16.0-beta.2).
import QtQuick
import Sluice

Item {
    id: root
    property real from: 0
    property real to: 1
    property real value: 0
    property real stepSize: 1
    property real home: 0
    property bool centred: false            // filled from the middle (a value that can go either way)
    property bool dimmed: false
    property bool bare: false               // (only the handle: its owner draws the track)
    property var mixer: null                // (holds the save while the slider is held)
    signal moved(real value)
    property real held: NaN
    readonly property real shown: isNaN(held) ? value : held
    readonly property bool pressed: mouse.pressed
    implicitWidth: 160; implicitHeight: 22
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    function frac(v) { return to === from ? 0 : Math.max(0, Math.min(1, (v - from) / (to - from))) }
    function snap(v) { v = Math.max(from, Math.min(to, v)); return Math.round(v / stepSize) * stepSize }
    function set(v, hold) {
        v = snap(v)
        if (hold) { if (isNaN(held) && mixer) mixer.hold(true); held = v }
        moved(v)
    }
    function release() { if (!isNaN(held)) { if (mixer) mixer.hold(false); held = NaN } }
    Component.onDestruction: release()
    Rectangle {
        visible: !root.bare
        anchors.verticalCenter: parent.verticalCenter; width: parent.width; height: 6; radius: 3
        color: Theme.well; border.color: "#1cffffff"
        Rectangle {
            readonly property real a: root.centred ? Math.min(0.5, root.frac(root.shown)) : 0
            readonly property real b: root.centred ? Math.max(0.5, root.frac(root.shown)) : root.frac(root.shown)
            x: parent.width * a; width: parent.width * (b - a); height: 6; radius: 3; color: Theme.text; opacity: root.dimmed ? 0.4 : 1
        }
        Rectangle { visible: root.centred; x: parent.width / 2; y: -2; width: 1; height: 10; color: "#33ffffff" }
    }
    Rectangle {
        x: root.width * root.frac(root.shown) - 3; anchors.verticalCenter: parent.verticalCenter
        width: 6; height: 18; radius: 3; color: root.dimmed ? Theme.faint : "#ffffff"; border.color: root.activeFocus ? Theme.yellow : "#0d0e10"
    }
    MouseArea {
        id: mouse
        anchors.fill: parent
        preventStealing: true
        cursorShape: Qt.PointingHandCursor
        function at(x) { return root.from + (root.to - root.from) * Math.max(0, Math.min(1, x / root.width)) }
        onPressed: function(e) { root.forceActiveFocus(); root.set(at(e.x), true) }
        onPositionChanged: function(e) { if (pressed) root.set(at(e.x), true) }
        onReleased: root.release()
        onCanceled: root.release()
        onDoubleClicked: { root.release(); root.moved(root.home) }
        // (0.16.0-beta.12: a step for each notch. A touchpad or a fine wheel sends many small turns, and each was a whole
        // step; a sideways one counted as down.)
        property real rest: 0
        onWheel: function(w) {
            if (!root.activeFocus) { w.accepted = false; return }
            w.accepted = true
            rest += w.angleDelta.y !== 0 ? w.angleDelta.y : w.pixelDelta.y * 4
            var notches = rest > 0 ? Math.floor(rest / 120) : Math.ceil(rest / 120)
            if (notches === 0) return
            rest -= notches * 120
            root.set(root.value + notches * root.stepSize, false)
        }
    }
    Keys.onLeftPressed: set(value - stepSize, false)
    Keys.onRightPressed: set(value + stepSize, false)
}
