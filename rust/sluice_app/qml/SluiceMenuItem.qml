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
        font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
        wrapMode: Text.WordWrap
        verticalAlignment: Text.AlignVCenter
    }
    indicator: Text {
        visible: item.checkable && item.checked
        x: 8; anchors.verticalCenter: parent.verticalCenter
        text: "✓"; color: Theme.accent
        font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
    }
    background: Rectangle {
        radius: 2
        color: item.highlighted && item.enabled ? Theme.fillHi : "transparent"
    }
}
