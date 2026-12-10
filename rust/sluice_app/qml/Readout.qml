// SPDX-License-Identifier: GPL-3.0-or-later
// The Console look's dial readouts (0.15.0-beta.17; ui_readouts in the Python window): the small live display under the
// number in every dial, in one of sixteen styles, drawn from the channel's level as it changes (Sluice measures loudness,
// not pitch, so the bar-shaped styles move with the sound's loudness). Styles are designed in a 96 x 30 box and scaled to
// fit; style L (code rain) fills the dial's centre behind the number instead. It covers the whole dial; `box` is where the
// readout goes.
import QtQuick
import QtQuick.Window
import Sluice

Canvas {
    id: root
    property string style: "A"
    property real level: 0          // the sound now, 0..1 on the dial's scale
    property color color: Theme.listen
    property color light: Theme.listenText
    property rect box: Qt.rect(0, 0, 96, 30)
    property real fieldRadius: 30
    property bool running: true
    readonly property var glyphs: "01ΔΣΨΩ◊7ACEF3958"
    readonly property var shape: [0.55, 0.85, 1, 0.95, 0.85, 0.75, 0.66, 0.6, 0.54, 0.48, 0.42, 0.36, 0.3, 0.24, 0.18, 0.12]
    readonly property var nodes: [[8, 6], [10, 24], [22, 14], [32, 4], [34, 26], [46, 15], [58, 5], [60, 25], [72, 14], [82, 4], [86, 25], [92, 14]]
    readonly property var syn: [[0, 2], [1, 2], [2, 3], [2, 4], [3, 5], [4, 5], [3, 6], [5, 6], [5, 7], [4, 7], [6, 8], [7, 8], [6, 9], [8, 9], [8, 10], [9, 11], [10, 11], [0, 1]]

    // what a readout remembers between frames (ReadoutState)
    property var st: fresh()
    function fresh() {
        var s = { level: 0, phase: Math.random() * 6, hist: [], spec: [], peaks: [], fall: [], frames: [], orbit: 0, angle: 0,
                  blips: [], warp: [2, 6, 10], particles: [], syn: {}, rain: null }
        for (var i = 0; i < 32; i++) s.hist.push(0)
        for (i = 0; i < 16; i++) { s.spec.push(0); s.peaks.push(0) }
        for (i = 0; i < 6; i++) { var row = []; for (var j = 0; j < 16; j++) row.push(0); s.fall.push(row) }
        return s
    }
    function glyph() { return glyphs.charAt(Math.floor(Math.random() * glyphs.length)) }
    function rain() {
        if (!st.rain) {
            st.rain = []
            for (var c = 0; c < 12; c++) {
                var cells = []
                for (var i = 0; i < 11; i++) cells.push([glyph(), Math.random() * 0.25])
                st.rain.push({ speed: 0.3 + Math.random() * 0.5, acc: Math.random(), cells: cells })
            }
        }
        return st.rain
    }

    // one step (about nine to twenty-four a second, as Smoothness says): only what this style draws is worked out
    function step(lvIn) {
        var s = st, lv0 = Math.max(0, Math.min(1, lvIn)), i
        s.level = s.level * 0.45 + lv0 * 0.55
        var lv = s.level, st_ = style
        s.phase += 0.9
        s.hist.shift(); s.hist.push(lv)
        if ("CFO".indexOf(st_) >= 0) {
            for (i = 0; i < 16; i++) {
                s.spec[i] = Math.min(1, shape[i] * lv * (0.6 + 0.5 * Math.random()) * 1.3)
                s.peaks[i] = Math.max(s.spec[i], s.peaks[i] - 0.035)
            }
        }
        if ("FO".indexOf(st_) >= 0) { s.fall.pop(); s.fall.unshift(s.spec.slice()) }
        if (st_ === "B") {
            var amp = lv * 13, pts = []
            for (var x = 0; x < 97; x += 2) {
                var y = 15 + Math.sin(x * 0.28 + s.phase) * amp * (0.75 + 0.25 * Math.sin(x * 0.07 + s.phase * 0.5))
                pts.push([x, y + (Math.random() - 0.5) * amp * 0.25])
            }
            s.frames.unshift(pts); if (s.frames.length > 4) s.frames.pop()
        }
        if (st_ === "G") s.orbit += 0.12 + lv * 0.5
        if (st_ === "H") {
            s.angle = (s.angle + 0.32) % (Math.PI * 2)
            if (lv > 0.35) s.blips.push([s.angle, 3 + lv * 11, 0])
            s.blips = s.blips.map(function(b) { return [b[0], b[1], b[2] + 1] }).filter(function(b) { return b[2] < 18 })
        }
        if (st_ === "K") {
            s.warp = s.warp.map(function(w) { return w + 0.6 + lv * 0.9 }).filter(function(w) { return w < 14 })
            if (lv > 0.5 && (s.warp.length === 0 || s.warp[s.warp.length - 1] > 2.2)) s.warp.push(0)
        }
        if (st_ === "N") {
            for (i = 0; i < Math.round(lv * 5); i++) {
                var a = Math.random() * Math.PI * 2, sp = 0.6 + lv * 2.4 * Math.random()
                s.particles.push([48, 15, Math.cos(a) * sp * 1.8, Math.sin(a) * sp * 0.7, 1])
            }
            s.particles = s.particles.map(function(p) { return [p[0] + p[2], p[1] + p[3], p[2], p[3], p[4] - 0.09] })
                .filter(function(p) { return p[4] > 0 && p[0] > -2 && p[0] < 98 }).slice(-60)
        }
        if (st_ === "P") {
            var aged = {}
            for (var key in s.syn) if (s.syn[key] + 1 <= 6) aged[key] = s.syn[key] + 1
            s.syn = aged
            var fires = Math.random() < lv ? (lv > 0.7 ? 3 : 1) : 0
            for (i = 0; i < fires; i++) s.syn[Math.floor(Math.random() * syn.length)] = 0
        }
        if (st_ === "L") {
            var cols = rain()
            for (var c = 0; c < cols.length; c++) {
                var col = cols[c]
                col.acc += col.speed * (0.6 + lv)
                for (i = 0; i < col.cells.length; i++) if (Math.random() < 0.06) col.cells[i][0] = glyph()
                while (col.acc >= 1) {
                    col.acc -= 1
                    var head = [glyph(), Math.random() < 0.15 + lv * 0.8 ? 1 : 0.05]
                    col.cells = [head].concat(col.cells.slice(0, 10).map(function(e) { return [e[0], e[1] * 0.8] }))
                }
            }
        }
        requestPaint()
    }

    Timer {
        interval: Theme.smoothness === "light" ? 111 : Theme.smoothness === "max" ? 42 : 67
        repeat: true
        // Reduce effects: the readouts hold still (drawn once)
        // (and nothing is drawn while the window is hidden in the tray or minimized)
        running: root.running && root.visible && root.style !== "" && !Theme.reduce && root.Window.window !== null
                 && root.Window.window.visible && root.Window.window.visibility !== Window.Minimized
        // (0.15.0-beta.22) a channel with no sound: once its readout has settled (about three seconds, when its history has
        // emptied) it holds still until the sound comes back. Most channels are silent most of the time, and their readouts
        // kept drawing 15 times a second.
        onTriggered: {
            if (root.level > 0.004) root.quiet = 0
            else if (root.quiet < 48) root.quiet++
            if (root.quiet < 48) root.step(root.level)
        }
    }
    property int quiet: 0
    Component.onCompleted: step(level)
    onStyleChanged: step(level)

    function rgba(c, a) { return Qt.rgba(c.r, c.g, c.b, a) }
    function ellipse(g, cx, cy, rx, ry) { g.beginPath(); g.ellipse(cx - rx, cy - ry, 2 * rx, 2 * ry) }
    function halo(g, color, width) {
        if (Theme.reduce) return
        g.save(); g.strokeStyle = rgba(color, 0.22); g.lineWidth = width + 2.5; g.stroke(); g.restore()
    }
    function line(g, x1, y1, x2, y2) { g.beginPath(); g.moveTo(x1, y1); g.lineTo(x2, y2); g.stroke() }

    onPaint: {
        var g = getContext("2d")
        g.reset()
        if (style === "") return
        var s = st, lv = s.level, color = root.color, lt = root.light, white = Theme.text, dim = "#151c26", i, j
        g.lineCap = "round"; g.lineJoin = "round"
        if (style === "L") { field(g); return }
        g.save()
        g.translate(box.x, box.y)
        g.scale(box.width / 96, box.height / 30)
        if (style === "A") {
            var hist = s.hist.slice(-24)
            for (i = 0; i < hist.length; i++) {
                var hh = Math.max(1.5, hist[i] * 28)
                g.fillStyle = hist[i] > 0.85 ? white : color
                g.fillRect(i * 4, (30 - hh) / 2, 2.2, hh)
            }
        } else if (style === "B") {
            g.strokeStyle = dim; g.lineWidth = 0.6; line(g, 0, 15, 96, 15)
            for (i = 0; i < s.frames.length; i++) {
                var f = s.frames[i]
                g.beginPath(); g.moveTo(f[0][0], f[0][1])
                for (j = 1; j < f.length; j++) g.lineTo(f[j][0], f[j][1])
                if (i === 0) halo(g, color, 1.3)
                g.strokeStyle = rgba(color, [1, 0.45, 0.22, 0.1][i]); g.lineWidth = i === 0 ? 1.3 : 0.8; g.stroke()
            }
        } else if (style === "C") {
            for (i = 0; i < 16; i++) {
                var hc = Math.max(1, s.spec[i] * 27)
                g.fillStyle = s.spec[i] > 0.85 ? Theme.mute : color
                g.fillRect(i * 6, 29 - hc, 4.4, hc)
                g.fillStyle = white
                g.fillRect(i * 6, 27.5 - s.peaks[i] * 27, 4.4, 1.2)
            }
        } else if (style === "D") {
            var h20 = s.hist.slice(-20)
            for (var col = 0; col < h20.length; col++) {
                for (var row = 0; row < 4; row++) {
                    var on = (row + 0.5) / 4 <= h20[col] * 1.05
                    g.fillStyle = on && row === 3 ? white : on ? color : dim
                    g.fillRect(col * 4.8 + 0.5, 25 - row * 7, 3, 3)
                }
            }
        } else if (style === "E") {
            g.strokeStyle = Theme.edge; g.lineWidth = 0.7; ellipse(g, 48, 15, 14.5, 14.5); g.stroke()
            g.strokeStyle = dim; g.lineWidth = 0.6; line(g, 33, 15, 63, 15); line(g, 48, 0, 48, 30)
            for (i = 0; i < 36; i++) {
                var t = i / 36 * Math.PI * 2, rr = lv * (0.75 + 0.25 * Math.random())
                var ex = 48 + Math.sin(t * 2 + s.phase) * rr * 13, ey = 15 + Math.sin(t * 3 + s.phase * 1.3) * rr * 13
                g.fillStyle = rgba(lt, 0.4 + 0.6 * Math.random()); g.fillRect(ex - 0.7, ey - 0.7, 1.4, 1.4)
            }
        } else if (style === "F") {
            for (var ri = 0; ri < s.fall.length; ri++) {
                for (var ci = 0; ci < 16; ci++) {
                    var x = s.fall[ri][ci]
                    g.fillStyle = rgba(x > 0.8 ? white : x > 0.5 ? lt : color, Math.min(1, 0.08 + x) * (1 - ri * 0.12))
                    g.fillRect(ci * 6, ri * 5, 5.4, 4.4)
                }
            }
        } else if (style === "G") {
            g.strokeStyle = rgba(color, 0.35); g.lineWidth = 0.6
            var degs = [0, 60, 120]
            for (i = 0; i < 3; i++) { g.save(); g.translate(48, 15); g.rotate(degs[i] * Math.PI / 180); ellipse(g, 0, 0, 17, 5); g.stroke(); g.restore() }
            var core = 2.2 + lv * 2.6
            if (!Theme.reduce) { g.fillStyle = rgba(color, 0.3); ellipse(g, 48, 15, core + 2.5, core + 2.5); g.fill() }
            g.fillStyle = white; ellipse(g, 48, 15, core, core); g.fill()
            for (var kk = 0; kk < 3; kk++) {
                var rad = degs[kk] * Math.PI / 180
                for (j = 0; j < 4; j++) {
                    var tt = s.orbit * (1 + kk * 0.25) + kk * 2.1 - j * 0.22
                    var ox = 17 * Math.cos(tt), oy = 5 * Math.sin(tt)
                    var px = 48 + ox * Math.cos(rad) - oy * Math.sin(rad), py = 15 + ox * Math.sin(rad) + oy * Math.cos(rad)
                    g.fillStyle = rgba(lt, [1, 0.45, 0.25, 0.12][j]); ellipse(g, px, py, j === 0 ? 1.6 : 0.9, j === 0 ? 1.6 : 0.9); g.fill()
                }
            }
        } else if (style === "H") {
            var rings = [[14.5, Theme.edge], [9.5, "#1d2633"], [4.5, "#1d2633"]]
            for (i = 0; i < 3; i++) { g.strokeStyle = rings[i][1]; g.lineWidth = 0.6; ellipse(g, 48, 15, rings[i][0], rings[i][0]); g.stroke() }
            g.beginPath(); g.moveTo(48, 15); g.arc(48, 15, 14.5, s.angle - 0.7, s.angle); g.closePath()
            g.fillStyle = rgba(color, 0.14); g.fill()
            g.strokeStyle = lt; g.lineWidth = 0.9; line(g, 48, 15, 48 + 14.5 * Math.cos(s.angle), 15 + 14.5 * Math.sin(s.angle))
            for (i = 0; i < s.blips.length; i++) {
                var b = s.blips[i]
                g.fillStyle = rgba(white, 1 - b[2] / 18); g.fillRect(48 + b[1] * Math.cos(b[0]) - 1, 15 + b[1] * Math.sin(b[0]) - 1, 2, 2)
            }
        } else if (style === "I") {
            var h24 = s.hist.slice(-24)
            for (i = 0; i < h24.length; i++) {
                var xi = i * 4 + 2, ph = i * 0.42 + s.phase * 0.5, am = 3 + h24[i] * 9, c1 = Math.cos(ph)
                var y1 = 15 + Math.sin(ph) * am, y2 = 15 - Math.sin(ph) * am
                if (i % 2 === 0) { g.strokeStyle = rgba(color, 0.15 + h24[i] * 0.4); g.lineWidth = 0.6; line(g, xi, y1, xi, y2) }
                g.fillStyle = rgba(color, 0.35 + 0.65 * (c1 + 1) / 2); ellipse(g, xi, y1, 1 + 0.25 * (c1 + 1), 1 + 0.25 * (c1 + 1)); g.fill()
                g.fillStyle = rgba(lt, 0.35 + 0.65 * (1 - c1) / 2); ellipse(g, xi, y2, 1 + 0.25 * (1 - c1), 1 + 0.25 * (1 - c1)); g.fill()
            }
        } else if (style === "J") {
            g.strokeStyle = dim; g.lineWidth = 0.6; line(g, 0, 15, 96, 15)
            var h16 = s.hist.slice(-16)
            g.beginPath(); g.moveTo(0, 15)
            for (i = 0; i < h16.length; i++) {
                var xj = i * 6, aj = h16[i] > 0.3 ? h16[i] * 13 : 0.6
                var pts = [[1.6, 0], [2.4, -aj], [3.2, aj * 0.55], [4.0, 0], [6.0, 0]]
                for (j = 0; j < pts.length; j++) g.lineTo(xj + pts[j][0], 15 + pts[j][1])
            }
            halo(g, Theme.live, 1.1)
            g.strokeStyle = Theme.live; g.lineWidth = 1.1; g.stroke()
            g.fillStyle = white; ellipse(g, 96, 15, 1.8, 1.8); g.fill()
        } else if (style === "K") {
            for (i = 0; i < s.warp.length; i++) {
                var w = s.warp[i]
                g.strokeStyle = rgba(lt, Math.max(0, 1 - w / 14)); g.lineWidth = 0.4 + w * 0.08; ellipse(g, 48, 15, w * 3.4, w * 1.15); g.stroke()
            }
            g.strokeStyle = rgba(white, lv * 0.7); g.lineWidth = 0.6
            for (i = 0; i < 8; i++) {
                var ak = i / 8 * Math.PI * 2 + 0.3, r1 = 6 + lv * 8, r2 = r1 + 3 + lv * 10
                line(g, 48 + Math.cos(ak) * r1 * 2.6, 15 + Math.sin(ak) * r1 * 0.9, 48 + Math.cos(ak) * r2 * 2.6, 15 + Math.sin(ak) * r2 * 0.9)
            }
            g.fillStyle = white; ellipse(g, 48, 15, 1.6, 1.6); g.fill()
        } else if (style === "M") {
            var ax = s.phase * 0.35, ay = s.phase * 0.55, sc = 6 + lv * 6, verts = []
            for (var vx = -1; vx <= 1; vx += 2) for (var vy = -1; vy <= 1; vy += 2) for (var vz = -1; vz <= 1; vz += 2) {
                var yy1 = vy * Math.cos(ax) - vz * Math.sin(ax), zz1 = vy * Math.sin(ax) + vz * Math.cos(ax)
                var xx2 = vx * Math.cos(ay) + zz1 * Math.sin(ay), zz2 = -vx * Math.sin(ay) + zz1 * Math.cos(ay)
                var fz = 1 + zz2 * 0.18
                verts.push([48 + xx2 * sc * fz, 14 + yy1 * sc * 0.9 * fz, zz2])
            }
            var edges = [[0, 1], [0, 2], [1, 3], [2, 3], [4, 5], [4, 6], [5, 7], [6, 7], [0, 4], [1, 5], [2, 6], [3, 7]]
            for (i = 0; i < edges.length; i++) {
                var va = verts[edges[i][0]], vb = verts[edges[i][1]]
                g.strokeStyle = rgba(lt, 0.45 + 0.4 * ((va[2] + vb[2]) / 4 + 0.5)); g.lineWidth = 0.8; line(g, va[0], va[1], vb[0], vb[1])
            }
            g.fillStyle = white
            for (i = 0; i < verts.length; i++) g.fillRect(verts[i][0] - 0.9, verts[i][1] - 0.9, 1.8, 1.8)
            g.strokeStyle = rgba(color, 0.3); g.lineWidth = 0.6; line(g, 30, 28, 66, 28)
        } else if (style === "N") {
            for (i = 0; i < s.particles.length; i++) {
                var p = s.particles[i], size = 0.8 + p[4] * 1.2
                g.fillStyle = rgba(p[4] > 0.75 ? white : lt, p[4]); g.fillRect(p[0], p[1], size, size)
            }
            var coreN = 1.6 + lv * 1.8
            if (!Theme.reduce) { g.fillStyle = rgba(color, 0.35); ellipse(g, 48, 15, coreN + 2.5, coreN + 2.5); g.fill() }
            g.fillStyle = white; ellipse(g, 48, 15, coreN, coreN); g.fill()
        } else if (style === "O") {
            var framesO = [s.spec, s.fall.length > 1 ? s.fall[1] : s.spec]
            for (i = 0; i < 2; i++) {
                g.beginPath()
                for (var kO = 0; kO < 65; kO++) {
                    var tO = kO / 64 * Math.PI * 2
                    var band = Math.floor((kO < 32 ? kO : 64 - kO) / 2) % 16
                    var rO = 6 + framesO[i][band] * 8 + Math.sin(tO * 6 + s.phase) * lv * 0.8
                    var xO = 48 + Math.cos(tO) * rO * 1.25, yO = 15 + Math.sin(tO) * rO * 0.95
                    if (kO === 0) g.moveTo(xO, yO); else g.lineTo(xO, yO)
                }
                g.closePath()
                if (i === 0) {
                    g.fillStyle = rgba(color, 0.1); g.fill(); halo(g, color, 1.0)
                    g.strokeStyle = lt; g.lineWidth = 1.0
                } else {
                    g.strokeStyle = rgba(color, 0.3); g.lineWidth = 0.7
                }
                g.stroke()
            }
            g.fillStyle = white; ellipse(g, 48, 15, 3.2, 3.2); g.fill()
        } else if (style === "P") {
            var hot = {}
            g.strokeStyle = Theme.edge; g.lineWidth = 0.6
            for (i = 0; i < syn.length; i++) line(g, nodes[syn[i][0]][0], nodes[syn[i][0]][1], nodes[syn[i][1]][0], nodes[syn[i][1]][1])
            for (var sk in s.syn) {
                var pair = syn[sk], o = 1 - s.syn[sk] / 7
                hot[pair[0]] = Math.max(hot[pair[0]] || 0, o); hot[pair[1]] = Math.max(hot[pair[1]] || 0, o)
                g.strokeStyle = rgba(lt, o); g.lineWidth = 1.0
                line(g, nodes[pair[0]][0], nodes[pair[0]][1], nodes[pair[1]][0], nodes[pair[1]][1])
            }
            for (i = 0; i < nodes.length; i++) {
                var hv = hot[i] || 0
                g.fillStyle = hv > 0.5 ? white : hv > 0 ? lt : Theme.edgeHi
                ellipse(g, nodes[i][0], nodes[i][1], 1.2 + hv * 1.2, 1.2 + hv * 1.2); g.fill()
            }
        }
        g.restore()
    }

    // style L: the rain fills the circle behind the number
    function field(g) {
        var cx = width / 2, cy = height / 2, radius = fieldRadius
        var stepX = radius * 2 / 12, stepY = radius * 2 / 10.5
        g.font = Math.max(6, radius * 0.17).toFixed(1) + "px '" + Theme.monoFamily + "'"
        g.textAlign = "center"; g.textBaseline = "middle"
        var cols = rain()
        for (var ci = 0; ci < cols.length; ci++) {
            for (var ri = 0; ri < cols[ci].cells.length; ri++) {
                var cell = cols[ci].cells[ri], e = cell[1]
                var x = cx - radius + (ci + 0.5) * stepX, y = cy - radius + (ri + 0.8) * stepY
                var d = Math.sqrt((x - cx) * (x - cx) + (y - cy) * (y - cy))
                if (d >= radius) continue
                var fade = d > radius * 0.8 ? 0.5 : 0.85
                g.fillStyle = rgba(e > 0.9 ? Theme.text : e > 0.45 ? root.light : root.color, Math.max(0.1, e) * fade)
                g.fillText(cell[0], x, y)
            }
        }
    }
}
