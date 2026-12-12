// SPDX-License-Identifier: GPL-3.0-or-later
// A dialog over the window, in each look: a title with a close button, what it holds, and its buttons. Esc or a click
// outside closes it. (0.15.0-beta.24: one frame for every dialog, lit as the look's panels are, with a ✕ and dividers.)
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
    property bool showClose: true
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
    Item {
        id: panel
        anchors.centerIn: parent
        width: root.shownWidth
        height: Math.min(titleText.implicitHeight + 14 + body.implicitHeight + (buttonRow.children.length ? 14 + buttonRow.implicitHeight : 0) + 2 * root.padding,
                         root.height - 32)
        MouseArea { anchors.fill: parent }  // (a click inside does not close it)
        // the frame (0.15.0-beta.24): lit from above, a fine edge, a bright top line, and in Console the accent's tab. (Plain
        // rectangles: a drawing here made Qt lay the dialog out again and again.)
        Rectangle {
            anchors.fill: parent
            radius: Theme.clean ? 18 : 0
            gradient: Gradient {
                GradientStop { position: 0; color: Theme.clean ? (Theme.frosted ? "#30333d" : "#2c3039") : "#131a25" }
                GradientStop { position: Theme.clean ? 1 : 0.3; color: Theme.clean ? "#202329" : "#0c1118" }
                GradientStop { position: 1; color: Theme.clean ? "#202329" : "#090d12" }
            }
            border.color: Theme.clean ? Qt.rgba(1, 1, 1, 0.09) : "#2a3748"
        }
        Rectangle { x: Theme.clean ? 18 : 1; y: 1; width: parent.width - 2 * x; height: 1; color: Theme.clean ? Qt.rgba(1, 1, 1, 0.12) : "#4a5d76" }
        Rectangle { visible: !Theme.clean; x: 16; y: -1; width: 48; height: 3; color: Theme.accent }
        // the dividers under the title and over the buttons
        Rectangle { anchors.left: parent.left; anchors.right: parent.right; anchors.top: titleText.bottom; anchors.topMargin: 7; height: 1; color: Theme.clean ? Qt.rgba(1, 1, 1, 0.07) : "#1c2533" }
        Rectangle { visible: buttonRow.children.length > 0; anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: buttonRow.top; anchors.bottomMargin: 7; height: 1; color: Theme.clean ? Qt.rgba(1, 1, 1, 0.07) : "#1c2533" }
        Text {
            id: titleText
            x: root.padding; y: root.padding
            width: root.availableWidth - (root.showClose ? 36 : 0)
            text: Theme.cased(root.title)
            color: Theme.text
            font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily
            font.pixelSize: Theme.px(17); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2
            wrapMode: Text.WordWrap
            Accessible.role: Accessible.Heading
        }
        Text {   // ✕: closes, as Esc does
            visible: root.showClose
            anchors.right: parent.right; anchors.rightMargin: root.padding - 6
            y: root.padding - 4
            width: 30; height: 30
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            text: "✕"
            color: closeMouse.containsMouse ? Theme.text : Theme.dim
            font.family: Theme.textFamily; font.pixelSize: Theme.px(15)
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: "Close"
            Keys.onReturnPressed: root.close()
            Keys.onSpacePressed: root.close()
            MouseArea { id: closeMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.close() }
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
