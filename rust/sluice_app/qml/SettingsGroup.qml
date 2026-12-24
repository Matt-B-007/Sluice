// SPDX-License-Identifier: GPL-3.0-or-later
// A group of settings (0.16.0-beta.10): a heading, if it has one, over its rows on a quiet sheet.
import QtQuick
import Sluice

Column {
    id: root
    property string title: ""
    default property alias rows: list.data
    width: parent ? parent.width : 400
    Words { visible: root.title !== ""; topPadding: 20; bottomPadding: 8; text: root.title; size: 12; weight: 1; color: Theme.dim }
    Rectangle {
        width: root.width; height: list.height
        radius: 11; color: Theme.group; border.color: "#12ffffff"
        Column { id: list; x: 16; width: parent.width - 32 }
    }
}
