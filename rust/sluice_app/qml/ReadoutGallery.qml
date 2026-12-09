// SPDX-License-Identifier: GPL-3.0-or-later
// All sixteen dial readouts at once (0.15.0-beta.17), for the drawing test (SLUICE_SNAPSHOT_VIEW=readouts).
import QtQuick
import Sluice

Rectangle {
    color: Theme.bg
    Grid {
        anchors.centerIn: parent
        columns: 8
        spacing: 12
        Repeater {
            model: Theme.readoutStyles
            Column {
                required property var modelData
                required property int index
                spacing: 2
                Dial { width: 150; height: 150; db: -6; live: 0.35 + (index % 5) * 0.15; color: index % 2 ? Theme.cast : Theme.listen; readout: modelData[0] }
                Text { text: modelData[0] + "  " + modelData[1]; color: Theme.text2; font.family: Theme.monoFamily; font.pixelSize: 11; anchors.horizontalCenter: parent.horizontalCenter }
            }
        }
    }
}
