// SPDX-License-Identifier: GPL-3.0-or-later
// One ring of chunky blocks (0.16.0-beta.1): the sound fills it block by block, each block fading in and out on its own,
// and a white bracket marks the level you set. Open at the bottom: 300° from −150° (bottom left) round to +150°.
// `reversed` fills from the other end (the inner Stream ring runs counter-clockwise). Muted: red outlines, no fill.
import QtQuick
import Sluice

Canvas {
    id: root
    property int blocks: 12
    property real outer: Math.min(width, height) / 2      // the ring's outer radius, in pixels
    property real thickness: 11
    property color color: Theme.you
    property bool reversed: false
    property bool muted: false
    property real live: 0            // the sound now, 0..1 of the ring
    property real setPos: NaN        // where the level is set, 0..1 (NaN: no bracket)
    property bool ends: true         // the end marks
    property bool lit: false         // pointed at: a dashed ring outside it
    property real gap: 3.2           // degrees between blocks
    property bool fromCentre: false  // Tone: lit from the top towards `centrePos` (left warmer, right brighter)
    property real centrePos: 0.5
    property bool immediate: false   // a setting, not the sound: shown as it is, without the meter's fall
    property color muteColor: Theme.red
    onCentrePosChanged: requestPaint()
    onMuteColorChanged: requestPaint()
    renderStrategy: Canvas.Cooperative

    // quick up (about 60 ms), slow down (about 600 ms), so it never jitters
    property real shown: 0
    onLiveChanged: step()
    Component.onCompleted: step()   // (0.16.0-beta.3: a sound or setting that is there from the start, and never changes)
    // (0.16.0-beta.2) a ring that cannot be seen (the other tab, a window in the tray) neither counts nor draws; it
    // starts again from the sound as it is when it shows
    function step() {
        if (!visible) return
        var t = muted ? 0 : Math.max(0, Math.min(1, live))
        if (immediate) shown = t
        else if (t > shown) shown = shown + (t - shown) * 0.85
        else shown = shown + (t - shown) * Math.min(1, Theme.frameMs / 600)
        if (Math.abs(shown - t) < 0.002) shown = t   // (there, so the timer below stops)
        var q = Math.round(shown * blocks * 8)   // (drawn again only when a block's brightness moves an eighth)
        if (q !== drawnStep) { drawnStep = q; requestPaint() }
    }
    // (0.16.0-beta.3) the fall goes on by itself: a channel gone silent sends 0 again and again, which is no change, so
    // the ring stayed lit where the sound stopped. This runs only while the ring is not yet at the sound.
    Timer {
        interval: Theme.frameMs
        repeat: true
        running: root.visible && !root.immediate && root.shown !== (root.muted ? 0 : Math.max(0, Math.min(1, root.live)))
        onTriggered: root.step()
    }
    property int drawnStep: -1
    onVisibleChanged: if (visible) { shown = muted ? 0 : Math.max(0, Math.min(1, live)); drawnStep = -1; requestPaint() }
    onSetPosChanged: requestPaint()
    onMutedChanged: requestPaint()
    onColorChanged: requestPaint()
    onLitChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onOuterChanged: requestPaint()

    function rad(deg) { return (deg - 90) * Math.PI / 180 }
    function sector(g, cx, cy, r0, r1, a0, a1) {
        g.beginPath()
        g.arc(cx, cy, r1, rad(a0), rad(a1), false)
        g.arc(cx, cy, r0, rad(a1), rad(a0), true)
        g.closePath()
    }
    function line(g, cx, cy, ra, rb, deg) {
        var a = rad(deg)
        g.beginPath(); g.moveTo(cx + ra * Math.cos(a), cy + ra * Math.sin(a)); g.lineTo(cx + rb * Math.cos(a), cy + rb * Math.sin(a)); g.stroke()
    }
    onPaint: {
        var g = getContext("2d"); g.reset()
        var cx = width / 2, cy = height / 2, r1 = outer, r0 = outer - thickness
        if (r0 <= 1 || width <= 0) return
        var step = 300 / blocks
        var c = Qt.color(muted ? muteColor : color)
        var fillTo = muted ? 0 : shown * blocks
        var mid = blocks / 2, to = centrePos * blocks
        g.lineWidth = 1
        for (var k = 0; k < blocks; k++) {
            var idx = reversed ? blocks - 1 - k : k
            var a0 = -150 + idx * step + gap / 2, a1 = -150 + (idx + 1) * step - gap / 2
            var cover = fromCentre ? Math.max(0, Math.min(k + 1, Math.max(to, mid)) - Math.max(k, Math.min(to, mid)))
                                   : Math.max(0, Math.min(1, fillTo - k))
            sector(g, cx, cy, r0, r1, a0, a1)
            if (cover > 0.01) {
                g.fillStyle = Qt.rgba(c.r, c.g, c.b, cover)
                g.fill()
            }
            g.strokeStyle = Qt.rgba(c.r, c.g, c.b, muted ? 0.75 : 0.28)
            g.stroke()
        }
        if (ends) {
            g.lineWidth = 2
            g.strokeStyle = Qt.rgba(c.r, c.g, c.b, muted ? 0.9 : 0.6)
            line(g, cx, cy, r0 - 3, r1 + 3, -152)
            line(g, cx, cy, r0 - 3, r1 + 3, 152)
        }
        if (!isNaN(setPos)) {
            var p = Math.max(0, Math.min(1, setPos))
            g.lineWidth = Math.max(2, thickness / 4)
            g.strokeStyle = muted ? muteColor : "#ffffff"
            line(g, cx, cy, r0 - 2, r1 + 5, reversed ? 150 - 300 * p : -150 + 300 * p)
        }
        if (lit) {
            g.lineWidth = 1.5
            g.strokeStyle = Qt.rgba(c.r, c.g, c.b, 0.8)
            g.setLineDash([2, 3])
            g.beginPath(); g.arc(cx, cy, r1 + 6, 0, 2 * Math.PI); g.stroke()
            g.setLineDash([])
        }
    }
}
