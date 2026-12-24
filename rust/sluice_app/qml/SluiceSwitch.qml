// SPDX-License-Identifier: GPL-3.0-or-later
// A switch you can see at a glance: white when on, with its words, if it has any, beside it.
import QtQuick
import QtQuick.Controls
import Sluice

Switch {
    id: toggle
    padding: 0
    indicator: Rectangle {
        implicitWidth: 36; implicitHeight: 21
        x: toggle.leftPadding; y: (toggle.height - height) / 2
        radius: 10.5
        color: toggle.checked ? Theme.text : "#3a3b40"
        border.color: toggle.visualFocus ? Theme.yellow : "transparent"; border.width: 2
        opacity: toggle.enabled ? 1 : 0.45
        Rectangle {
            width: 17; height: 17; radius: 8.5; y: 2
            x: toggle.checked ? parent.width - width - 2 : 2
            color: toggle.checked ? Theme.ink : "#d4d5d8"
            Behavior on x { enabled: !Theme.reduce; NumberAnimation { duration: 120 } }
        }
    }
    contentItem: Text {
        text: toggle.text; leftPadding: toggle.text ? toggle.indicator.width + 10 : toggle.indicator.width; verticalAlignment: Text.AlignVCenter
        color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); wrapMode: Text.WordWrap
    }
}
