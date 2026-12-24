// SPDX-License-Identifier: GPL-3.0-or-later
// A dialog over the window: a title with a close button, what it holds, and its buttons. Esc or a click
// outside closes it.
// (Drawn inside the window rather than as a separate layer, so it is part of the window's picture and its keyboard order.)
import QtQuick
import Sluice

FocusScope {
    id: root
    property string title: ""
    default property alias content: body.data
    property alias buttons: buttonRow.data
    property real dialogWidth: 460
    property real padding: 24
    property bool showClose: true
    // never wider or taller than the window (0.15.0-beta.19: a tall dialog ran off a small window): what does not fit
    // scrolls, with the title and the buttons kept in view
    readonly property real shownWidth: Math.min(dialogWidth, width - 32)
    readonly property real availableWidth: shownWidth - 2 * padding
    signal closed()
    onVisibleChanged: Theme.openDialogs += visible ? 1 : -1
    Component.onDestruction: if (visible) Theme.openDialogs--
    anchors.fill: parent
    visible: false
    z: 100
    function open() { visible = true; forceActiveFocus() }
    function close() { if (visible) { visible = false; if (parent) parent.forceActiveFocus(); closed() } }
    Keys.onEscapePressed: close()
    Rectangle { anchors.fill: parent; color: Theme.shade; MouseArea { anchors.fill: parent; onClicked: root.close() } }
    Item {
        id: panel
        anchors.centerIn: parent
        width: root.shownWidth
        height: Math.min(titleText.implicitHeight + 14 + body.implicitHeight + (buttonRow.children.length ? 14 + buttonRow.implicitHeight : 0) + 2 * root.padding,
                         root.height - 32)
        MouseArea { anchors.fill: parent }  // (a click inside does not close it)
        // the frame: one quiet sheet with a fine edge (plain rectangles: a drawing here made Qt lay the
        // dialog out again and again)
        Rectangle {
            anchors.fill: parent
            radius: 14
            color: Theme.sheet
            border.color: Theme.edge
        }
        Text {
            id: titleText
            x: root.padding; y: root.padding
            width: root.availableWidth - (root.showClose ? 36 : 0)
            text: root.title
            color: Theme.text
            font.family: Theme.boldFamily
            font.pixelSize: Theme.px(18)
            wrapMode: Text.WordWrap
            Accessible.role: Accessible.Heading
        }
        HudButton {   // ✕: closes, as Esc does
            visible: root.showClose
            anchors.right: parent.right; anchors.rightMargin: root.padding - 10
            y: root.padding - 4; width: 30; height: 30
            flat: true; icon: "x"
            onClicked: root.close()
            Accessible.name: "Close"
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
                color: "#33ffffff"
            }
        }
        Row {
            id: buttonRow
            spacing: 8
            // (0.16.0-beta.10) in the narrowest window, smaller rather than past the edge
            scale: Math.min(1, root.availableWidth / Math.max(1, implicitWidth)); transformOrigin: Item.Right
            anchors.right: parent.right; anchors.rightMargin: root.padding
            anchors.bottom: parent.bottom; anchors.bottomMargin: root.padding
        }
    }
}
