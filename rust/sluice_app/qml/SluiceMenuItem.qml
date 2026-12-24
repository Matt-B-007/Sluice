// SPDX-License-Identifier: GPL-3.0-or-later
// A line of a SluiceMenu (0.15.0-beta.29): lit under the mouse, a tick when chosen, greyed when it cannot be chosen, and
// long lines wrap rather than run past the menu's edge.
import QtQuick
import QtQuick.Controls
import Sluice

MenuItem {
    id: item
    implicitHeight: Math.max(30, label.implicitHeight + 10)
    contentItem: Text {
        id: label
        leftPadding: item.checkable ? 24 : 6
        rightPadding: 6
        text: item.text
        color: !item.enabled ? Theme.faint : item.highlighted ? Theme.text : Theme.text2
        font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        wrapMode: Text.WordWrap
        verticalAlignment: Text.AlignVCenter
    }
    indicator: Icon { visible: item.checkable && item.checked; x: 6; anchors.verticalCenter: parent.verticalCenter; name: "check"; size: 14 }
    background: Rectangle {
        radius: 7
        color: item.highlighted && item.enabled ? Theme.chosen : "transparent"
    }
}
