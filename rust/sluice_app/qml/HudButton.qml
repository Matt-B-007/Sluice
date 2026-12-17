// SPDX-License-Identifier: GPL-3.0-or-later
// A button (0.16.0-beta.1): a quiet filled block with sentence-case words. On (checked): filled in its colour with dark
// words; a red tone that is on is a mute. `tone` other than the text colour colours the words while it is off.
import QtQuick
import Sluice

Item {
    id: root
    property string text: ""
    property string sub: ""                 // a second, small line (the big buttons: "talk for 10 seconds")
    property color tone: Theme.text
    property bool checkable: false
    property bool checked: false
    property bool accent: false              // (kept for the dialogs that set it)
    property real fontSize: 12
    signal clicked()
    implicitWidth: Math.max(measure.advanceWidth, sub !== "" ? subMeasure.advanceWidth : 0) + 28
    TextMetrics { id: measure; font: label.font; text: root.text }
    TextMetrics { id: subMeasure; font: subLabel.font; text: root.sub }
    implicitHeight: sub !== "" ? 44 : 28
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
    opacity: enabled ? 1 : 0.45

    Rectangle {
        anchors.fill: parent
        radius: 2
        color: root.checked ? root.tone : (mouse.pressed ? "#2ad4eef6" : root.hovered ? Theme.fillHi : Theme.fill)
        border.color: root.activeFocus && root.focusByKeys ? Theme.you : (!root.plain && !root.checked ? Qt.rgba(Qt.color(root.tone).r, Qt.color(root.tone).g, Qt.color(root.tone).b, 0.5) : "transparent")
        border.width: 1
    }
    Text {
        id: label
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: root.sub !== "" ? -7 : 0
        width: Math.min(Math.ceil(measure.advanceWidth * 1.04) + 4, root.width - 12)
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
        text: root.text
        color: root.checked ? Theme.bg : (root.plain ? Theme.text : root.tone)
        font.family: Theme.textFamily
        font.pixelSize: Theme.px(root.fontSize)
    }
    Text {
        id: subLabel
        visible: root.sub !== ""
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: label.bottom
        width: Math.min(Math.ceil(subMeasure.advanceWidth * 1.04) + 4, root.width - 12)
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
        text: root.sub
        color: root.checked ? "#2b3a40" : Theme.dim
        font.family: Theme.textFamily
        font.pixelSize: Theme.px(9.5)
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
