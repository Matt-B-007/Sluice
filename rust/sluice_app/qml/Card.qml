// SPDX-License-Identifier: GPL-3.0-or-later
// A card (0.16.0-beta.1): a quiet surface with small corner ticks, a little lighter and outlined when selected.
// `index` is the small number in the top left (00 the mic, 01… the channels); `title` the spaced name beside it.
import QtQuick
import Sluice

Item {
    id: root
    property string index: ""
    property string title: ""
    property color titleColor: Theme.you
    property bool selected: false
    property bool dashed: false
    property real pad: 16
    default property alias content: holder.data
    readonly property alias head: headRow
    Rectangle {
        anchors.fill: parent
        visible: !root.dashed
        radius: 2
        color: root.selected ? Theme.surfaceHi : Theme.surface
        border.color: root.selected ? "#33d4eef6" : "transparent"
        border.width: 1
    }
    Canvas {   // dashed outline (the + tiles)
        anchors.fill: parent
        visible: root.dashed
        onPaint: {
            var g = getContext("2d"); g.reset()
            g.strokeStyle = "#26d4eef6"; g.lineWidth = 1; g.setLineDash([3, 3])
            g.strokeRect(0.5, 0.5, width - 1, height - 1)
        }
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
    }
    // the corner ticks
    Repeater {
        model: root.dashed ? 0 : 4
        Item {
            required property int index
            readonly property bool atRight: index % 2 === 1
            readonly property bool atBottom: index >= 2
            x: atRight ? root.width - 5 : -1
            y: atBottom ? root.height - 5 : -1
            width: 6; height: 6
            Rectangle { x: parent.atRight ? 5 : 0; width: 1; height: 6; color: Theme.tick }
            Rectangle { y: parent.atBottom ? 5 : 0; width: 6; height: 1; color: Theme.tick }
        }
    }
    Row {
        id: headRow
        visible: root.title !== ""
        x: root.pad; y: root.pad - 1
        spacing: 12
        Text { visible: root.index !== ""; text: root.index; color: Theme.dim; font.family: Theme.monoFamily; font.pixelSize: Theme.px(9); anchors.verticalCenter: parent.verticalCenter }
        Text { text: root.title.toUpperCase(); color: root.titleColor; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); font.letterSpacing: 3.2; anchors.verticalCenter: parent.verticalCenter }
    }
    Item { id: holder; anchors.fill: parent }
}
