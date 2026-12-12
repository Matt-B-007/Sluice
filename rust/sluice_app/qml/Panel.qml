// SPDX-License-Identifier: GPL-3.0-or-later
// A panel in each look (0.15.0-beta.24). Console: cut corner, lit from above, a glowing tab in the panel's colour. Clean:
// rounded, lit from above, a soft shadow. Glass: the frost (the background blurred) at the panel's place, a rim along the
// edge that shows the background slightly magnified as thick glass does, a coloured fringe, a bright rim and a shine.
// Everything is one drawing, made again only when the panel's size, the look or the background changes: nothing here
// moves with the sound.
import QtQuick
import Sluice

Item {
    id: root
    property color tone: Theme.listen
    property Item backdrop: null   // the window's Backdrop (Glass: the picture and the frost)
    property real radius: Theme.clean ? 20 : 0
    default property alias content: inner.data
    property real padding: 16

    Canvas {
        id: frame
        // room around the panel for its shadow, which falls downwards: 18 at the sides (the widest spread), 8 above (the
        // spread less the drop, and Console's tab glow) and 30 below (spread and drop). (0.15.0-beta.24: a canvas keeps a
        // picture its own size, so 32 all round cost about 1 MB more, measured.)
        readonly property real mx: 18
        readonly property real mt: 8
        readonly property real mb: 30
        x: -mx; y: -mt; width: root.width + 2 * mx; height: root.height + mt + mb
        readonly property string frost: root.backdrop && Theme.frosted ? root.backdrop.frostSource : ""
        readonly property string sharp: root.backdrop && Theme.frosted ? root.backdrop.source : ""
        onFrostChanged: if (frost) loadImage(frost)
        onSharpChanged: if (sharp) loadImage(sharp)
        onImageLoaded: requestPaint()

        function shape(g, x, y, w, h, r) {
            g.beginPath()
            if (Theme.clean) {
                r = Math.max(0, Math.min(r, w / 2, h / 2))
                g.moveTo(x + r, y); g.lineTo(x + w - r, y); g.arcTo(x + w, y, x + w, y + r, r); g.lineTo(x + w, y + h - r)
                g.arcTo(x + w, y + h, x + w - r, y + h, r); g.lineTo(x + r, y + h); g.arcTo(x, y + h, x, y + h - r, r)
                g.lineTo(x, y + r); g.arcTo(x, y, x + r, y, r)
            } else {
                var c = 16
                g.moveTo(x, y); g.lineTo(x + w, y); g.lineTo(x + w, y + h - c); g.lineTo(x + w - c, y + h); g.lineTo(x, y + h)
            }
            g.closePath()
        }
        // where the panel's rectangle is in the background picture (shown cropped to fill the window), in the picture's
        // own pixels, shrunk around its middle by `mag` (the rim's magnification)
        function sourceRect(scale, mag) {
            var b = root.backdrop, ps = b.pictureSize
            if (!ps.width || !ps.height) return null
            var s0 = Math.max(b.width / ps.width, b.height / ps.height)
            var ox = (b.width - ps.width * s0) / 2, oy = (b.height - ps.height * s0) / 2
            var at = root.mapToItem(b, 0, 0), w = root.width / mag, h = root.height / mag
            var x = at.x + (root.width - w) / 2, y = at.y + (root.height - h) / 2
            // (inside the picture: the canvas draws nothing from a rectangle that reaches past its edge)
            var iw = ps.width * scale, ih = ps.height * scale
            var sx = Math.max(0, (x - ox) / s0 * scale), sy = Math.max(0, (y - oy) / s0 * scale)
            var sw = Math.max(1, Math.min(w / s0 * scale, iw - sx)), sh = Math.max(1, Math.min(h / s0 * scale, ih - sy))
            if (sx >= iw || sy >= ih) return null
            return [sx, sy, sw, sh]
        }

        // a soft shadow under the panel: its shape a few times, each a little larger and fainter. (Not the canvas's own
        // shadowBlur: with it, Qt laid the window out again and again once another window opened.)
        function shadow(g, x, y, w, h, r, spread, drop, alpha) {
            var steps = 7
            for (var i = steps; i >= 1; i--) {
                var e = spread * i / steps
                shape(g, x - e, y - e + drop * i / steps, w + 2 * e, h + 2 * e, r + e)
                g.fillStyle = "rgba(0,0,0," + (alpha / steps) + ")"; g.fill()
            }
        }
        onPaint: {
            var g = getContext("2d"); g.reset()
            g.translate(mx, mt)   // (the panel's own corner at 0, 0)
            var M = 0, w = root.width, h = root.height, r = root.radius
            if (w <= 0 || h <= 0) return
            if (!Theme.clean) {
                // Console: lit from above, a shadow below, the outline, a bright top edge, the glowing tab
                shadow(g, M, M, w, h, 0, 14, 10, 0.5)
                var cg = g.createLinearGradient(0, M, 0, M + h)
                cg.addColorStop(0, "#121924"); cg.addColorStop(0.38, "#0c1118"); cg.addColorStop(1, "#090d12")
                shape(g, M, M, w, h, 0); g.fillStyle = cg; g.fill()
                shape(g, M + 0.5, M + 0.5, w - 1, h - 1, 0); g.lineWidth = 1; g.strokeStyle = "#243040"; g.stroke()
                g.beginPath(); g.moveTo(M + 1, M + 0.5); g.lineTo(M + w - 1, M + 0.5); g.strokeStyle = "#44566e"; g.stroke()
                var tc = Qt.color(root.tone)
                if (!Theme.reduce) {   // (the tab's glow: wider, fainter copies behind it)
                    g.fillStyle = Qt.rgba(tc.r, tc.g, tc.b, 0.12); g.fillRect(M + 10, M - 5, 60, 11)
                    g.fillStyle = Qt.rgba(tc.r, tc.g, tc.b, 0.22); g.fillRect(M + 13, M - 3, 54, 7)
                }
                g.fillStyle = root.tone; g.fillRect(M + 16, M - 1, 48, 3)
                return
            }
            if (!Theme.frosted) {
                // Clean: lit from above, a soft shadow, a fine edge and a highlight along the top
                shadow(g, M, M, w, h, r, 16, 10, 0.34)
                var lg = g.createLinearGradient(0, M, 0, M + h)
                lg.addColorStop(0, "#2a2e37"); lg.addColorStop(0.4, "#23262e"); lg.addColorStop(1, "#1f2229")
                shape(g, M, M, w, h, r); g.fillStyle = lg; g.fill()
                shape(g, M + 0.5, M + 0.5, w - 1, h - 1, r); g.lineWidth = 1; g.strokeStyle = "rgba(255,255,255,0.05)"; g.stroke()
                g.beginPath(); g.moveTo(M + r, M + 1); g.lineTo(M + w - r, M + 1); g.strokeStyle = "rgba(255,255,255,0.09)"; g.stroke()
                return
            }
            // Glass: the shadow, then the frost at this panel's place
            shadow(g, M, M, w, h, r, 18, 12, 0.32)
            shape(g, M, M, w, h, r); g.fillStyle = "#1b1e26"; g.fill()
            var fs = frost && isImageLoaded(frost) && root.backdrop ? sourceRect(480 / Math.max(1, root.backdrop.pictureSize.width), 1) : null
            g.save(); shape(g, M, M, w, h, r); g.clip()
            if (fs) g.drawImage(frost, fs[0], fs[1], fs[2], fs[3], M, M, w, h)
            // (darker glass behind the words, so they read over a bright background: more with more frost)
            g.fillStyle = "rgba(12,14,22," + (0.24 + Theme.glass * 0.3) + ")"; g.fillRect(M, M, w, h)
            var tint = 0.03 + Theme.glass * 0.08
            var tg = g.createLinearGradient(M, M, M + w * 0.6, M + h)
            tg.addColorStop(0, "rgba(255,255,255," + (tint + 0.06) + ")"); tg.addColorStop(0.45, "rgba(255,255,255," + tint + ")")
            tg.addColorStop(1, "rgba(255,255,255," + (tint + 0.02) + ")")
            g.fillStyle = tg; g.fillRect(M, M, w, h)
            g.restore()
            // the rim: the sharp background, magnified a little around the panel's middle, in a band along the edge
            var rs = sharp && isImageLoaded(sharp) ? sourceRect(1, 1.08) : null
            if (rs) {
                var band = 13
                g.save(); g.fillRule = Qt.OddEvenFill
                shape(g, M, M, w, h, r)
                // (the inner edge of the band, added to the same path: odd-even leaves only the band)
                var ir = Math.max(4, r - band), ix = M + band, iy = M + band, iw = w - 2 * band, ih = h - 2 * band
                g.moveTo(ix + ir, iy); g.lineTo(ix + iw - ir, iy); g.arcTo(ix + iw, iy, ix + iw, iy + ir, ir); g.lineTo(ix + iw, iy + ih - ir)
                g.arcTo(ix + iw, iy + ih, ix + iw - ir, iy + ih, ir); g.lineTo(ix + ir, iy + ih); g.arcTo(ix, iy + ih, ix, iy + ih - ir, ir)
                g.lineTo(ix, iy + ir); g.arcTo(ix, iy, ix + ir, iy, ir); g.closePath()
                g.clip()
                g.globalAlpha = 0.92
                g.drawImage(sharp, rs[0], rs[1], rs[2], rs[3], M, M, w, h)
                g.globalAlpha = 1; g.fillStyle = "rgba(255,255,255,0.05)"; g.fillRect(M, M, w, h)
                g.restore()
            }
            // the coloured fringe (cyan at the top left, magenta at the bottom right), the bright rim and the shine
            var fg = g.createLinearGradient(M, M, M + w, M + h)
            fg.addColorStop(0, "rgba(120,225,255,0.38)"); fg.addColorStop(0.42, "rgba(120,225,255,0)")
            fg.addColorStop(0.58, "rgba(255,120,220,0)"); fg.addColorStop(1, "rgba(255,120,220,0.32)")
            shape(g, M + 2.5, M + 2.5, w - 5, h - 5, Math.max(0, r - 2.5)); g.lineWidth = 1.5; g.strokeStyle = fg; g.stroke()
            var rim = 0.35 + 0.55 * 0.6
            var rg = g.createLinearGradient(M, M, M + w * 0.5, M + h)
            rg.addColorStop(0, "rgba(255,255,255," + rim + ")"); rg.addColorStop(0.5, "rgba(255,255,255,0.12)")
            rg.addColorStop(1, "rgba(255,255,255,0.14)")
            shape(g, M + 0.75, M + 0.75, w - 1.5, h - 1.5, Math.max(0, r - 0.75)); g.lineWidth = 1.5; g.strokeStyle = rg; g.stroke()
            g.save(); shape(g, M, M, w, h, r); g.clip()
            // (a soft glow from the top left, fading every way: light caught on the glass)
            var sg = g.createRadialGradient(M + w * 0.22, M - h * 0.1, 0, M + w * 0.22, M - h * 0.1, Math.max(w * 0.55, 60))
            sg.addColorStop(0, "rgba(255,255,255," + (rim * 0.32) + ")"); sg.addColorStop(1, "rgba(255,255,255,0)")
            g.fillStyle = sg; g.fillRect(M, M, w, h)
            g.restore()
        }
        Connections {
            target: Theme
            function onLookChanged() { frame.requestPaint() }
            function onGlassChanged() { frame.requestPaint() }
            function onReduceChanged() { frame.requestPaint() }
        }
        Connections { target: root.backdrop; ignoreUnknownSignals: true; function onChanged() { frame.requestPaint() } }
        Connections { target: root; function onToneChanged() { frame.requestPaint() } function onRadiusChanged() { frame.requestPaint() } }
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
    }
    Item { id: inner; anchors.fill: parent; anchors.margins: root.padding }
}
