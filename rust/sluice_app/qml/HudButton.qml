// SPDX-License-Identifier: GPL-3.0-or-later
// A button (0.16.0-beta.10): dark and slightly raised. The one to press (or one that is on) is white; with a coral `tone` it
// is coral when on (muted on the stream) and has coral words when off (what cannot be undone). `flat` is words alone.
import QtQuick
import Sluice

Item {
    id: root
    property string text: ""
    property string icon: ""
    property string sub: ""                 // a second, small line
    property color tone: Theme.text
    property bool checkable: false
    property bool checked: false
    property bool flat: false
    property bool quiet: false              // (on, and nothing to look at: an outline, 0.16.0-beta.17)
    property real fontSize: 13
    signal clicked()
    readonly property real wanted: (icon !== "" ? picture.width : 0) + (icon !== "" && text !== "" ? 7 : 0) + (text !== "" ? Math.ceil(label.implicitWidth) : 0)
    implicitWidth: Math.max(wanted, sub !== "" ? subWords.implicitWidth : 0) + (flat ? 14 : 26)
    implicitHeight: sub !== "" ? Theme.px(44) : Theme.px(30)
    activeFocusOnTab: true
    Accessible.role: Accessible.Button
    Accessible.name: root.text
    Accessible.checkable: root.checkable
    Accessible.checked: root.checked
    Keys.onSpacePressed: activate()
    Keys.onReturnPressed: activate()
    function activate() { if (enabled) clicked() }  // (the owner changes `checked`, from the mixer)
    readonly property bool hovered: mouse.containsMouse
    readonly property bool plain: Qt.colorEqual(tone, Theme.text)
    readonly property color ink: quiet && checked ? Theme.dim : checked ? Theme.ink : plain ? (flat && !hovered ? Theme.dim : Theme.text) : Qt.colorEqual(tone, Theme.stream) ? Theme.streamText : tone
    opacity: enabled ? 1 : 0.45

    Rectangle {
        anchors.fill: parent
        visible: !root.flat
        radius: 8
        color: root.quiet ? Theme.well : root.tone
        border.color: root.activeFocus && root.focusByKeys ? (root.checked && !root.quiet ? Theme.yellow : Theme.text) : root.checked ? (root.quiet ? "#33ffffff" : "transparent") : "#050506"
        border.width: root.activeFocus && root.focusByKeys ? 2 : 1
        gradient: root.checked ? null : raised
        Gradient { id: raised
            GradientStop { position: 0; color: mouse.pressed ? "#1a1b1e" : root.hovered ? "#323338" : "#282a2d" }
            GradientStop { position: 1; color: mouse.pressed ? "#1a1b1e" : root.hovered ? "#26272b" : "#1b1c1f" }
        }
        Rectangle { visible: !root.checked; x: 7; y: 1; width: parent.width - 14; height: 1; color: "#18ffffff" }
        Rectangle { visible: root.checked && root.hovered; anchors.fill: parent; radius: 8; color: root.quiet ? "#10ffffff" : "#18000000" }
    }
    Rectangle { visible: root.flat && root.activeFocus && root.focusByKeys; anchors.fill: parent; radius: 7; color: "transparent"; border.color: Theme.text }
    Row {
        id: line
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: root.sub !== "" ? -7 : 0
        spacing: 7
        Icon { id: picture; visible: root.icon !== ""; name: root.icon; size: root.fontSize + 2; color: root.ink; anchors.verticalCenter: parent.verticalCenter }
        Words {
            id: label
            readonly property real room: root.width - (root.flat ? 8 : 12) - (picture.visible ? picture.width + 7 : 0)
            visible: root.text !== ""
            width: root.width > 0 && implicitWidth > room ? Math.max(0, room) : implicitWidth
            elide: Text.ElideRight
            text: root.text; size: root.fontSize; weight: root.checked ? 1 : 0
            color: root.ink
            anchors.verticalCenter: parent.verticalCenter
        }
    }
    Words {
        id: subWords
        visible: root.sub !== ""
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: line.bottom
        text: root.sub; size: 11; color: root.checked ? "#4a4b50" : Theme.dim
    }
    property bool focusByKeys: false
    property bool byMouse: false
    onActiveFocusChanged: { focusByKeys = activeFocus && !byMouse; byMouse = false }
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onPressed: root.byMouse = !root.activeFocus
        onClicked: { root.forceActiveFocus(); root.activate() }
    }
}
