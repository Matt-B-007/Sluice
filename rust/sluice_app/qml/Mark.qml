// SPDX-License-Identifier: GPL-3.0-or-later
// Sluice's logo in the window (0.16.0-beta.10): the S made of meter blocks, as tools/logo.py draws it.
import QtQuick
import Sluice

Item {
    id: root
    width: 24; height: 24
    readonly property real k: width / 24
    Repeater {
        model: [[3.2, 0, 17.6, 0], [3.2, 1, 7.2, 0], [3.2, 2, 7.2, 0], [11.6, 2, 9.2, 1], [13.6, 3, 7.2, 1], [3.2, 4, 17.6, 1]]
        Rectangle {
            required property var modelData
            x: modelData[0] * root.k; y: (1.6 + modelData[1] * 4.6) * root.k
            width: modelData[2] * root.k; height: 3.5 * root.k; radius: root.k
            antialiasing: true
            color: modelData[3] ? Theme.stream : Theme.text
        }
    }
    Accessible.ignored: true
}
