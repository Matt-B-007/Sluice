// SPDX-License-Identifier: GPL-3.0-or-later
// The link mark (0.16.0-beta.1): two chain loops, joined when You and Stream move together, apart and dim when not.
import QtQuick
import Sluice

Canvas {
    id: root
    property bool linked: false
    property color color: Theme.you
    implicitWidth: 22; implicitHeight: 22
    renderStrategy: Canvas.Cooperative
    onLinkedChanged: requestPaint()
    onColorChanged: requestPaint()
    onWidthChanged: requestPaint()
    function loop(g, x, y, w, h) {
        var r = h / 2
        g.beginPath()
        g.moveTo(x + r, y); g.lineTo(x + w - r, y); g.arc(x + w - r, y + r, r, -Math.PI / 2, Math.PI / 2, false)
        g.lineTo(x + r, y + h); g.arc(x + r, y + r, r, Math.PI / 2, 3 * Math.PI / 2, false)
        g.closePath(); g.stroke()
    }
    onPaint: {
        var g = getContext("2d"); g.reset()
        var s = Math.min(width, height) / 22
        g.translate(width / 2, height / 2); g.rotate(-Math.PI / 4); g.scale(s, s)
        g.lineWidth = 2
        g.strokeStyle = root.color
        g.globalAlpha = root.linked ? 1 : 0.6
        if (root.linked) { loop(g, -11, -4.5, 13, 9); loop(g, -2, -4.5, 13, 9) }
        else { loop(g, -14, -4.5, 12, 9); loop(g, 2, -4.5, 12, 9) }
    }
}
