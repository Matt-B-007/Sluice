// SPDX-License-Identifier: GPL-3.0-or-later
// A dialog over the window, in either look: a title, what it holds, and its buttons. Esc or a click outside closes it.
// (Drawn inside the window rather than as a separate layer, so it is part of the window's picture and its keyboard order.)
import QtQuick
import Sluice

FocusScope {
    id: root
    property string title: ""
    default property alias content: body.data
    property alias buttons: buttonRow.data
    property real dialogWidth: 460
    property real padding: 22
    readonly property real availableWidth: dialogWidth - 2 * padding
    signal closed()
    anchors.fill: parent
    visible: false
    z: 100
    function open() { visible = true; forceActiveFocus() }
    function close() { if (visible) { visible = false; closed() } }
    Keys.onEscapePressed: close()
    Rectangle { anchors.fill: parent; color: "#99000000"; MouseArea { anchors.fill: parent; onClicked: root.close() } }
    Rectangle {
        id: panel
        anchors.centerIn: parent
        width: root.dialogWidth
        height: column.implicitHeight + 2 * root.padding
        color: Theme.clean ? "#2a2d35" : "#0e1218"
        radius: Theme.clean ? 18 : 0
        border.color: Theme.clean ? Theme.edgeHi : Theme.accent
        MouseArea { anchors.fill: parent }  // (a click inside does not close it)
        Accessible.role: Accessible.Dialog
        Accessible.name: root.title
        Column {
            id: column
            x: root.padding; y: root.padding
            width: root.availableWidth
            spacing: 14
            Text {
                text: Theme.cased(root.title)
                color: Theme.text
                font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily
                font.pixelSize: Theme.px(17); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2
                width: parent.width; wrapMode: Text.WordWrap
                Accessible.role: Accessible.Heading
            }
            Column { id: body; spacing: 10; width: parent.width }
            Row { id: buttonRow; spacing: 8; anchors.right: parent.right }
        }
    }
}
