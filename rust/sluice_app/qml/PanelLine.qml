// SPDX-License-Identifier: GPL-3.0-or-later
// A line of the side panel or of a menu that does something (0.16.0-beta.10): a picture, words, and what stands on the right.
import QtQuick
import Sluice

Item {
    id: root
    property string icon: ""
    property string text: ""
    property string tail: ""
    property color color: Theme.text
    property bool opens: false              // (› on the right)
    default property alias extra: holder.data
    signal clicked()
    width: parent ? parent.width : 260; height: Theme.px(34)
    activeFocusOnTab: enabled
    Accessible.role: Accessible.Button
    Accessible.name: text + (tail ? ", " + tail : "")
    Keys.onReturnPressed: clicked()
    Keys.onSpacePressed: clicked()
    readonly property bool hot: mouse.containsMouse
    Rectangle { anchors.fill: parent; anchors.leftMargin: -8; anchors.rightMargin: -8; radius: 7; color: root.enabled && mouse.containsMouse ? "#0fffffff" : "transparent"; border.color: root.activeFocus && root.byKeys ? Theme.dim : "transparent" }
    Icon { id: picture; visible: root.icon !== ""; anchors.verticalCenter: parent.verticalCenter; name: root.icon; size: 15; color: Qt.colorEqual(root.color, Theme.text) ? Theme.dim : root.color }
    Words {
        x: picture.visible ? picture.width + 10 : 0; anchors.verticalCenter: parent.verticalCenter
        width: parent.width - x - (rightWords.visible ? rightWords.width + 8 : 0) - (arrow.visible ? 16 : 0) - (holder.width ? holder.width + 8 : 0)
        elide: Text.ElideRight; text: root.text; color: root.color
    }
    Words { id: rightWords; visible: root.tail !== ""; anchors.right: arrow.visible ? arrow.left : parent.right; anchors.rightMargin: arrow.visible ? 4 : 0; anchors.verticalCenter: parent.verticalCenter; text: root.tail; color: Theme.dim }
    Icon { id: arrow; visible: root.opens; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; name: "chevron-right"; size: 14; color: Theme.dim }
    property bool byKeys: false
    property bool byMouse: false
    onActiveFocusChanged: { byKeys = activeFocus && !byMouse; byMouse = false }
    MouseArea { id: mouse; anchors.fill: parent; anchors.leftMargin: -8; anchors.rightMargin: -8; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onPressed: root.byMouse = !root.activeFocus; onClicked: { root.forceActiveFocus(); root.clicked() } }
    Item { id: holder; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: childrenRect.width; height: childrenRect.height }
}
