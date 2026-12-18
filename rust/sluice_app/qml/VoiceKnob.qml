// SPDX-License-Identifier: GPL-3.0-or-later
// One of the three voice dials on the mic card (0.16.0-beta.1): Noise (Off, Low, High), Tone (warmer ⟷ brighter) and
// Steady (on or off). A small ring of blocks, its setting in the middle, its name under it and, in orange, what it is
// doing right now. Click to step a choice or switch it; drag up or down (or the wheel) to move it; Tone: double-click
// puts it back to the voice style's own tone.
import QtQuick
import Sluice

Item {
    id: root
    property string name: ""
    property string kind: "choice"         // "choice", "tilt" or "toggle"
    property var choices: []               // choice: [[value, word], …]
    property var value                     // the setting now
    property string word: ""               // shown in the middle (set by the owner for tilt)
    property string doing: ""              // what it is doing now (orange)
    property real r: 30
    signal picked(var value)
    implicitWidth: 2 * r + 60
    implicitHeight: 2 * r + 52
    activeFocusOnTab: true
    Accessible.role: kind === "toggle" ? Accessible.CheckBox : Accessible.Dial
    Accessible.name: name + ": " + ringWord
    readonly property int at: { for (var i = 0; i < choices.length; i++) if (choices[i][0] === value) return i; return 0 }
    readonly property string ringWord: kind === "choice" ? (choices[at] ? choices[at][1] : "") : kind === "toggle" ? (value ? "on" : "off") : word
    function step(n) {
        if (kind === "choice") picked(choices[Math.max(0, Math.min(choices.length - 1, at + n))][0])
        else if (kind === "toggle") picked(n > 0)
        else picked(Math.max(-6, Math.min(6, Math.round((value + n * 0.5) * 2) / 2)))
    }
    BlockRing {
        id: ring
        width: 2 * root.r + 14; height: width
        anchors.horizontalCenter: parent.horizontalCenter
        outer: root.r
        thickness: Math.max(6, root.r / 3)
        gap: 6
        ends: false
        immediate: true
        fromCentre: root.kind === "tilt"
        centrePos: root.kind === "tilt" ? 0.5 + root.value / 12 : 0.5
        live: root.kind === "choice" ? (root.choices.length > 1 ? 0.08 + 0.84 * root.at / (root.choices.length - 1) : 0)
              : root.kind === "toggle" ? (root.value ? 0.62 : 0) : 0
        setPos: root.kind === "tilt" ? 0.5 + root.value / 12 : NaN
        lit: mouse.containsMouse || root.activeFocus
        Component.onCompleted: { liveChanged() }
    }
    // (0.16.0-beta.2) a small knob (a short window) says its word under it, with its name: inside, "Low" and "on" ran over
    // the drawing
    readonly property bool small: r < 20
    Text {
        visible: !root.small
        anchors.centerIn: ring
        width: 2 * root.r - 10
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
        text: root.ringWord
        color: Theme.you
        font.family: Theme.textFamily
        font.pixelSize: Theme.px(root.ringWord.length > 7 ? 9 : 11)
    }
    Text {
        id: label
        anchors.top: ring.bottom; anchors.topMargin: 2
        anchors.horizontalCenter: parent.horizontalCenter
        text: root.small && root.ringWord ? root.name + " · " + root.ringWord : root.name
        color: Theme.you
        font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
    }
    Text {
        anchors.top: label.bottom; anchors.topMargin: 3
        anchors.horizontalCenter: parent.horizontalCenter
        width: root.width
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
        text: root.doing !== "" ? "● " + root.doing : ""
        color: Theme.stream
        font.family: Theme.monoFamily; font.pixelSize: Theme.px(9.5)
    }
    MouseArea {
        id: mouse
        anchors.fill: ring
        hoverEnabled: true
        preventStealing: true
        cursorShape: root.kind === "tilt" ? Qt.SizeVerCursor : Qt.PointingHandCursor
        property real startY: 0
        property real startValue: 0
        property bool moved: false
        onPressed: function(e) { root.forceActiveFocus(); startY = e.y; startValue = root.kind === "tilt" ? root.value : root.at; moved = false }
        onPositionChanged: function(e) {
            if (!pressed) return
            var d = (startY - e.y) / 14
            if (Math.abs(startY - e.y) > 6) moved = true
            if (!moved) return
            if (root.kind === "tilt") root.picked(Math.max(-6, Math.min(6, Math.round((startValue + d * 0.5) * 2) / 2)))
            else if (root.kind === "choice") root.picked(root.choices[Math.max(0, Math.min(root.choices.length - 1, Math.round(startValue + d / 2)))][0])
        }
        onClicked: {
            if (moved) return
            if (root.kind === "toggle") root.picked(!root.value)
            else if (root.kind === "choice") root.picked(root.choices[(root.at + 1) % root.choices.length][0])
        }
        onDoubleClicked: if (root.kind === "tilt") root.picked(0)
        onWheel: function(w) { w.accepted = true; root.step(w.angleDelta.y > 0 ? 1 : -1) }
    }
    Keys.onUpPressed: step(1)
    Keys.onDownPressed: step(-1)
    Keys.onSpacePressed: if (kind === "toggle") picked(!value); else step(1)
}
