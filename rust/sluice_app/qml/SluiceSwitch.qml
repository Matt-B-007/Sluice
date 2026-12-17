// SPDX-License-Identifier: GPL-3.0-or-later
// A switch you can see at a glance, in both looks (0.15.0-beta.19; Qt's own was a small grey box with a blue square): a pill
// that turns blue when on, with its words beside it.
import QtQuick
import QtQuick.Controls
import Sluice

Switch {
    id: toggle
    indicator: Rectangle {
        implicitWidth: 32; implicitHeight: 18
        x: toggle.leftPadding; y: (toggle.height - height) / 2
        radius: 9
        color: toggle.checked ? Theme.you : "#2ad4eef6"
        border.color: toggle.visualFocus ? Theme.you : "transparent"
        opacity: toggle.enabled ? 1 : 0.45
        Rectangle {
            width: 12; height: 12; radius: 6; y: 3
            x: toggle.checked ? parent.width - width - 3 : 3
            color: toggle.checked ? Theme.bg : Theme.dim
            Behavior on x { enabled: !Theme.reduce; NumberAnimation { duration: 120 } }
        }
    }
    contentItem: Text {
        text: toggle.text; leftPadding: toggle.text ? toggle.indicator.width + 10 : toggle.indicator.width; verticalAlignment: Text.AlignVCenter
        color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap
    }
}
