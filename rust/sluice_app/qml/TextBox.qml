// SPDX-License-Identifier: GPL-3.0-or-later
// A box to type in (0.16.0-beta.10), with a grey hint while it is empty and an icon if it has one.
import QtQuick
import Sluice

Rectangle {
    id: root
    property alias text: input.text
    property alias input: input
    property alias maximumLength: input.maximumLength
    property string hint: ""
    property string icon: ""
    property real size: 13
    signal accepted()
    function start() { input.forceActiveFocus(); input.selectAll() }
    implicitHeight: Theme.px(32); implicitWidth: 220
    radius: 8; color: Theme.well; border.color: input.activeFocus ? "#66ffffff" : "#26272b"
    Icon { id: picture; visible: root.icon !== ""; x: 12; anchors.verticalCenter: parent.verticalCenter; name: root.icon; size: root.size + 2; color: Theme.dim }
    TextInput {
        id: input
        x: picture.visible ? picture.x + picture.width + 9 : 12; width: parent.width - x - 10; height: parent.height
        verticalAlignment: TextInput.AlignVCenter; clip: true; selectByMouse: true
        color: Theme.text; selectionColor: Theme.stream; selectedTextColor: Theme.ink
        font.family: Theme.textFamily; font.pixelSize: Theme.px(root.size)
        onAccepted: root.accepted()
        Accessible.role: Accessible.EditableText
        Accessible.name: root.hint
        Words { visible: !input.text; width: parent.width; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: root.hint; size: root.size; color: Theme.faint }
    }
}
