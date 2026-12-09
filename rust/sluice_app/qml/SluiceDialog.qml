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
    // never wider or taller than the window (0.15.0-beta.19: a tall dialog ran off a small window): what does not fit
    // scrolls, with the title and the buttons kept in view
    readonly property real shownWidth: Math.min(dialogWidth, width - 32)
    readonly property real availableWidth: shownWidth - 2 * padding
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
        width: root.shownWidth
        height: Math.min(titleText.implicitHeight + 14 + body.implicitHeight + (buttonRow.children.length ? 14 + buttonRow.implicitHeight : 0) + 2 * root.padding,
                         root.height - 32)
        color: Theme.clean ? "#2a2d35" : "#0e1218"
        radius: Theme.clean ? 18 : 0
        border.color: Theme.clean ? Theme.edgeHi : Theme.accent
        MouseArea { anchors.fill: parent }  // (a click inside does not close it)
        Accessible.role: Accessible.Dialog
        Accessible.name: root.title
        Text {
            id: titleText
            x: root.padding; y: root.padding
            width: root.availableWidth
            text: Theme.cased(root.title)
            color: Theme.text
            font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily
            font.pixelSize: Theme.px(17); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2
            wrapMode: Text.WordWrap
            Accessible.role: Accessible.Heading
        }
        Flickable {
            id: scroller
            x: root.padding
            anchors.top: titleText.bottom; anchors.topMargin: 14
            anchors.bottom: buttonRow.children.length ? buttonRow.top : parent.bottom
            anchors.bottomMargin: buttonRow.children.length ? 14 : root.padding
            width: root.availableWidth + 10
            contentHeight: body.implicitHeight
            clip: contentHeight > height
            interactive: contentHeight > height
            boundsBehavior: Flickable.StopAtBounds
            Column { id: body; spacing: 10; width: root.availableWidth }
            // (a thin bar on the right while there is more to scroll)
            Rectangle {
                visible: scroller.contentHeight > scroller.height
                x: scroller.width - 4; width: 3; radius: 1.5
                y: scroller.contentY + scroller.height * scroller.visibleArea.yPosition
                height: Math.max(20, scroller.height * scroller.visibleArea.heightRatio)
                color: Theme.edgeHi
            }
        }
        Row {
            id: buttonRow
            spacing: 8
            anchors.right: parent.right; anchors.rightMargin: root.padding
            anchors.bottom: parent.bottom; anchors.bottomMargin: root.padding
        }
    }
}
