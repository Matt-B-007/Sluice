// SPDX-License-Identifier: GPL-3.0-or-later
// A short choice as buttons side by side, the chosen one lit (0.16.0-beta.1).
import QtQuick
import Sluice

Row {
    id: root
    property var options: []     // [[value, words], …]
    property var current
    property real buttonHeight: 24
    signal picked(var value)
    spacing: 4
    Repeater {
        model: root.options
        HudButton {
            required property var modelData
            height: root.buttonHeight
            text: modelData[1]
            checkable: true
            checked: root.current === modelData[0]
            onClicked: root.picked(modelData[0])
        }
    }
}
