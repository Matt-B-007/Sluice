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
        implicitWidth: 16; implicitHeight: 16
        x: box.leftPadding; y: box.topPadding + (Math.min(box.availableHeight, 22) - height) / 2
        radius: 2
        color: box.checked ? Theme.you : "transparent"
        border.color: box.visualFocus ? Theme.you : (box.checked ? Theme.you : Theme.dim)
        border.width: 1
        opacity: box.enabled ? 1 : 0.45
        Text { anchors.centerIn: parent; visible: box.checked; text: "✓"; color: Theme.bg; font.pixelSize: 12; font.bold: true }
    }
    contentItem: Text {
        text: box.text
        leftPadding: box.indicator.width + box.spacing
        verticalAlignment: Text.AlignVCenter
        wrapMode: Text.Wrap
        color: box.enabled ? Theme.text : Theme.dim
        font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
    }
}
