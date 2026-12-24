// SPDX-License-Identifier: GPL-3.0-or-later
// A menu in Sluice's look (0.15.0-beta.29: menus were the plain Qt style, and a disabled item looked like the others).
// `menuWidth` sets a width for a menu whose lines are long (the delay menu).
import QtQuick
import QtQuick.Controls
import Sluice

Menu {
    id: root
    property real menuWidth: 0
    width: menuWidth > 0 ? menuWidth : implicitWidth
    padding: 6
    background: Rectangle {
        implicitWidth: 220
        color: Theme.sheet
        border.color: Theme.edge
        radius: 12
    }
}
