// SPDX-License-Identifier: GPL-3.0-or-later
// One setting on the System tab (0.16.0-beta.1): its name (and a short note) on the left, its control on the right.
// Hidden while a search is typed that it does not match (its name or its other words).
import QtQuick
import Sluice

Item {
    id: root
    property string name: ""
    property string note: ""
    property string words: ""                // other words people may search for it by
    property string query: ""
    property real controlWidth: 200
    property bool danger: false
    default property alias control: holder.data
    readonly property bool matches: query.trim() === "" || (name + " " + note + " " + words).toLowerCase().indexOf(query.trim().toLowerCase()) >= 0
    visible: matches
    width: parent ? parent.width : 300
    height: visible ? Math.max(34, label.height + 14, holder.childrenRect.height + 10) : 0
    Column {
        id: label
        anchors.verticalCenter: parent.verticalCenter
        width: root.width - root.controlWidth - 12
        spacing: 1
        Text { width: parent.width; text: root.name; color: root.danger ? Theme.red : Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap }
        Text { visible: root.note !== ""; width: parent.width; text: root.note; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(10.5); wrapMode: Text.WordWrap }
    }
    Item {
        id: holder
        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
        width: root.controlWidth; height: childrenRect.height
    }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
}
