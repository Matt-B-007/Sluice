// SPDX-License-Identifier: GPL-3.0-or-later
// A checkbox in Sluice's look (0.15.0-beta.20): a rounded box that fills blue with a tick, and words that wrap onto the next
// line instead of running past the edge (a long device name ran out of the inputs dialog). Give it a width.
import QtQuick
import QtQuick.Controls
import Sluice

CheckBox {
    id: box
    spacing: 10
    indicator: Rectangle {
        implicitWidth: 20; implicitHeight: 20
        x: box.leftPadding; y: box.topPadding + (Math.min(box.availableHeight, 22) - height) / 2
        radius: Theme.clean ? 5 : 0
        color: box.checked ? Theme.listen : "transparent"
        border.color: box.activeFocus ? Theme.accent : (box.checked ? Theme.listen : Theme.edgeHi)
        border.width: 1.5
        opacity: box.enabled ? 1 : 0.45
        Text { anchors.centerIn: parent; visible: box.checked; text: "✓"; color: "#ffffff"; font.pixelSize: 14; font.bold: true }
    }
    contentItem: Text {
        text: box.text
        leftPadding: box.indicator.width + box.spacing
        verticalAlignment: Text.AlignVCenter
        wrapMode: Text.Wrap
        color: box.enabled ? Theme.text : Theme.dim
        font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
    }
}
