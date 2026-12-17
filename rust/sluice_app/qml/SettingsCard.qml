// SPDX-License-Identifier: GPL-3.0-or-later
// A card of settings on the System tab (0.16.0-beta.1): its title and its rows; hidden while a search matches none of them.
import QtQuick
import Sluice

Card {
    id: root
    property string query: ""
    default property alias rows: list.data
    readonly property bool anyShown: {
        if (query.trim() === "") return true
        for (var i = 0; i < list.children.length; i++) {
            var c = list.children[i]
            if (c.matches === true) return true
        }
        return false
    }
    visible: anyShown
    width: parent ? parent.width : 400
    height: visible ? list.y + list.height + 12 : 0
    Column {
        id: list
        x: 16; y: 44
        width: root.width - 32
        spacing: 2
    }
}
