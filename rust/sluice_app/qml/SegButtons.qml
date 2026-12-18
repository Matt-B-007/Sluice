// SPDX-License-Identifier: GPL-3.0-or-later
// A short choice as buttons side by side, the chosen one lit (0.16.0-beta.1).
import QtQuick
import Sluice

Row {
    id: root
    property var options: []     // [[value, words], …]
    property var current
    property real buttonHeight: 24
    // (0.16.0-beta.2) set, the buttons share this width equally (a narrow window: the Delay buttons ran off its left edge)
    property real fitWidth: 0
    signal picked(var value)
    spacing: 4
    Repeater {
        model: root.options
        HudButton {
            required property var modelData
            height: root.buttonHeight
            width: root.fitWidth > 0 ? (root.fitWidth - root.spacing * (root.options.length - 1)) / root.options.length : implicitWidth
            text: modelData[1]
            checkable: true
            checked: root.current === modelData[0]
            onClicked: root.picked(modelData[0])
        }
    }
}
