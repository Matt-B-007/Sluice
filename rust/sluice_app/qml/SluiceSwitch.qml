// SPDX-License-Identifier: GPL-3.0-or-later
// A switch you can see at a glance, in both looks (0.15.0-beta.19; Qt's own was a small grey box with a blue square): a pill
// that turns blue when on, with its words beside it.
import QtQuick
import QtQuick.Controls
import Sluice

Switch {
    id: toggle
    indicator: Rectangle {
        implicitWidth: 44; implicitHeight: 24
        x: toggle.leftPadding; y: (toggle.height - height) / 2
        radius: 12
        color: toggle.checked ? Theme.listen : (Theme.clean ? "#3a3d46" : "#1d2530")
        border.color: toggle.activeFocus ? Theme.accent : (toggle.checked ? Theme.listen : Theme.edgeHi)
        opacity: toggle.enabled ? 1 : 0.45
        Rectangle {
            width: 18; height: 18; radius: 9; y: 3
            x: toggle.checked ? parent.width - width - 3 : 3
            color: "#ffffff"
            Behavior on x { enabled: !Theme.reduce; NumberAnimation { duration: 120 } }
        }
    }
    contentItem: Text {
        text: toggle.text; leftPadding: toggle.text ? toggle.indicator.width + 10 : toggle.indicator.width; verticalAlignment: Text.AlignVCenter
        color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); wrapMode: Text.WordWrap
    }
}
