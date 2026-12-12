// SPDX-License-Identifier: GPL-3.0-or-later
// A panel in either look: Console's cut corner with a coloured tab, Clean's rounded glass (frosted over the background when
// Glass is on).
import QtQuick
import Sluice

Item {
    id: root
    property color tone: Theme.listen
    property Item backdrop: null   // the window's Backdrop, for the frost
    property real radius: Theme.clean ? 18 : 0
    default property alias content: inner.data
    property real padding: 16

    // Clean: the frost, the background blurred, showing through at this panel's place
    Item {
        anchors.fill: parent
        visible: Theme.frosted && root.backdrop !== null
        clip: true
        Image {
            property point at: root.backdrop ? root.mapToItem(root.backdrop, 0, 0) : Qt.point(0, 0)
            x: -at.x; y: -at.y
            width: root.backdrop ? root.backdrop.width : 0
            height: root.backdrop ? root.backdrop.height : 0
            source: root.backdrop ? root.backdrop.frost.source : ""
            sourceSize: Qt.size(120, 75)
            fillMode: Image.PreserveAspectCrop
            smooth: true
        }
        // (only while it shows: 0.15.0-beta.23. It was on with Glass at 0 too, where nothing shows through)
        layer.enabled: visible
        layer.smooth: true
    }
    Canvas {
        id: frame
        anchors.fill: parent
        onPaint: {
            var g = getContext("2d")
            g.reset()
            var w = width, h = height
            g.beginPath()
            if (Theme.clean) {
                var r = root.radius
                g.moveTo(r, 0); g.lineTo(w - r, 0); g.arcTo(w, 0, w, r, r); g.lineTo(w, h - r); g.arcTo(w, h, w - r, h, r)
                g.lineTo(r, h); g.arcTo(0, h, 0, h - r, r); g.lineTo(0, r); g.arcTo(0, 0, r, 0, r)
            } else {
                var c = 14
                g.moveTo(0, 0); g.lineTo(w, 0); g.lineTo(w, h - c); g.lineTo(w - c, h); g.lineTo(0, h)
            }
            g.closePath()
            g.fillStyle = Theme.frosted ? "#14ffffff" : Theme.panel
            g.fill()
            g.lineWidth = 1
            g.strokeStyle = Theme.edge
            g.stroke()
            if (!Theme.clean) {   // Console: the tab in the panel's colour
                g.fillStyle = root.tone
                g.fillRect(14, -1, 46, 3)
            }
        }
        Connections { target: Theme; function onLookChanged() { frame.requestPaint() } function onGlassChanged() { frame.requestPaint() } }
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
    }
    Item { id: inner; anchors.fill: parent; anchors.margins: root.padding }
}
