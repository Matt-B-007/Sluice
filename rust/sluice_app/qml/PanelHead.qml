// SPDX-License-Identifier: GPL-3.0-or-later
// The head of the side panel (0.16.0-beta.10): the channel's picture and name, a line under it (which may open something), ⋯.
import QtQuick
import Sluice

Item {
    id: root
    property string icon: ""
    property string title: ""
    property string sub: ""
    property bool subOpens: false
    property bool more: true
    property bool closes: false             // (a panel over the mixer, in a narrower window, has ✕)
    signal subClicked()
    signal moreClicked(Item from)
    signal closed()
    width: parent ? parent.width : 260; height: 40
    Rectangle { width: 38; height: 38; radius: 9; color: "#26272b"; Icon { anchors.centerIn: parent; name: root.icon; size: 20 } }
    Words { x: 50; y: 0; width: buttons.x - x - 6; elide: Text.ElideRight; text: root.title; size: 16; weight: 2; Accessible.role: Accessible.Heading }
    Item {
        id: line
        readonly property string text: root.sub
        signal clicked()
        onClicked: root.subClicked()
        enabled: root.subOpens
        activeFocusOnTab: root.subOpens
        Accessible.role: root.subOpens ? Accessible.Button : Accessible.StaticText
        Accessible.name: root.sub
        Keys.onReturnPressed: clicked()
        Keys.onSpacePressed: clicked()
        x: 50; y: 21; width: buttons.x - x - 6; height: 18
        readonly property color ink: activeFocus || subMouse.containsMouse ? Theme.text : Theme.dim
        Words { id: subWords; width: Math.min(implicitWidth, parent.width - (root.subOpens ? 18 : 0)); elide: Text.ElideRight; text: root.sub; color: line.ink }
        Icon { visible: root.subOpens; x: subWords.width + 5; y: 2; name: "chevron-down"; size: 13; color: line.ink }
        MouseArea { id: subMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: line.clicked() }
    }
    Row {
        id: buttons
        anchors.right: parent.right; anchors.rightMargin: -6; y: 3
        HudButton { id: dots; visible: root.more; flat: true; icon: "ellipsis"; width: 30; height: 30; fontSize: 15; onClicked: root.moreClicked(dots); Accessible.name: root.title + ": more" }
        HudButton { visible: root.closes; flat: true; icon: "x"; width: 30; height: 30; onClicked: root.closed(); Accessible.name: "Close" }
    }
}
