// SPDX-License-Identifier: GPL-3.0-or-later
// A mix's dial in either look (ui_dial.Dial in the Python window), with the 0.15.0-beta.16 depth and silver.
//   Console: a rendered well and raised bezel, 40 segments lit by the sound, the set level as an arc with a polished
//   silver needle and bead, the colour glowing in the well, a brushed silver lip on the bezel.
//   Clean: a rendered dip with the arc in a soft channel (silver rim), the level as a smooth arc with a silver bead, the
//   sound as a brighter inner arc.
// Drag up or down (or the wheel, or the arrow keys) to set the level.
import QtQuick
import Sluice

Item {
    id: root
    property real db: 0
    property real live: 0          // the sound now, 0..1 of the ring
    property color color: Theme.listen
    property color muteColor: Theme.mute
    property bool muted: false
    property bool linked: false
    property string caption: ""
    property string readout: ""     // the Console look's readout style under the number ("" for none)
    readonly property bool showsReadout: !Theme.clean && readout !== ""
    signal moved(real db)
    implicitWidth: 120
    implicitHeight: 120
    activeFocusOnTab: true
    Accessible.role: Accessible.Dial
    Accessible.name: caption + " level"
    Accessible.description: muted ? "muted" : Theme.levelText(db)

    readonly property real side: Math.min(width, height)
    readonly property real k: side / 120
    readonly property color shown: muted ? muteColor : color
    readonly property real pos: Theme.dbToPos(db)

    function pt(r, p) { var a = (135 + 270 * p) * Math.PI / 180; return [width / 2 + r * Math.cos(a), height / 2 + r * Math.sin(a)] }
    function rad(p) { return (135 + 270 * p) * Math.PI / 180 }
    function silverStroke(g, cx, cy) {
        var cg = g.createConicalGradient(cx, cy, Math.PI / 4)
        var stops = [[0, 245], [0.15, 150], [0.3, 230], [0.5, 120], [0.7, 235], [0.85, 140], [1, 245]]
        for (var i = 0; i < stops.length; i++) { var v = stops[i][1] / 255; cg.addColorStop(stops[i][0], Qt.rgba(v, v + 0.012, v + 0.03, 1)) }
        return cg
    }
    function bead(g, x, y, r) {
        var rg = g.createRadialGradient(x - r * 0.35, y - r * 0.4, 0, x - r * 0.35, y - r * 0.4, r * 1.3)
        rg.addColorStop(0, "#ffffff"); rg.addColorStop(0.35, "#d6dae2"); rg.addColorStop(0.75, "#8a919e"); rg.addColorStop(1, "#5a606c")
        g.beginPath(); g.arc(x, y, r, 0, 2 * Math.PI); g.fillStyle = rg; g.fill()
        g.lineWidth = Math.max(0.6, r * 0.25); g.strokeStyle = "#1e212a"; g.stroke()
    }

    // the depth: rendered light and shade (sluice/data/look), so it takes any panel's colour
    Image {
        anchors.centerIn: parent
        width: (Theme.clean ? 50 : 41) * root.k * 3.2
        height: width
        source: Theme.dataDir ? Theme.look_(Theme.clean ? "dip_clean" : "well_console") : ""
        smooth: true
        mipmap: true
    }
    // what changes rarely: the scale, the unlit ring, the bezel's lip (Console); the track and the rim (Clean)
    Canvas {
        id: base
        anchors.fill: parent
        renderStrategy: Canvas.Cooperative
        onPaint: {
            var g = getContext("2d"); g.reset()
            var k = root.k, cx = width / 2, cy = height / 2
            if (Theme.clean) {
                g.lineCap = "round"; g.lineWidth = 6 * k; g.strokeStyle = Theme.segOff
                g.beginPath(); g.arc(cx, cy, 48 * k, root.rad(0), root.rad(1)); g.stroke()
                g.lineCap = "butt"; g.globalAlpha = 0.55; g.lineWidth = 0.9 * k; g.strokeStyle = root.silverStroke(g, cx, cy)
                g.beginPath(); g.arc(cx, cy, 51.8 * k, root.rad(0), root.rad(1)); g.stroke(); g.globalAlpha = 1
                return
            }
            for (var i = 0; i < 21; i++) {
                var a = root.pt(55.5 * k, i / 20), b = root.pt(58 * k, i / 20)
                g.beginPath(); g.moveTo(a[0], a[1]); g.lineTo(b[0], b[1]); g.lineWidth = 0.8 * k; g.strokeStyle = "#2a3340"; g.stroke()
            }
            var marks = [25, 50, 75, 100, 125, 150]
            for (var m = 0; m < marks.length; m++) {
                var p = Theme.dbToPos(Theme.pctToDb(marks[m]))
                var full = marks[m] === 100
                var s = root.pt((full ? 53 : 54) * k, p), e = root.pt((full ? 59 : 58) * k, p)
                g.beginPath(); g.moveTo(s[0], s[1]); g.lineTo(e[0], e[1]); g.lineWidth = (full ? 1.6 : 1.2) * k
                g.strokeStyle = full ? Theme.text : "#5d6878"; g.stroke()
            }
            g.lineWidth = 2.4 * k; g.strokeStyle = root.muted ? "#2a171b" : Theme.segOff
            for (var j = 0; j < 40; j++) {
                var q = (j + 0.5) / 40, u = root.pt(43 * k, q), v = root.pt(51 * k, q)
                g.beginPath(); g.moveTo(u[0], u[1]); g.lineTo(v[0], v[1]); g.stroke()
            }
            g.globalAlpha = 0.7; g.lineWidth = 1.1 * k; g.strokeStyle = root.silverStroke(g, cx, cy)
            g.beginPath(); g.arc(cx, cy, 53 * k, root.rad(0), root.rad(1)); g.stroke(); g.globalAlpha = 1
        }
    }
    // the sound now: the lit segments and the glow (Console), the inner arc and the soft fill (Clean)
    Canvas {
        id: liveLayer
        anchors.fill: parent
        renderStrategy: Canvas.Cooperative
        onPaint: {
            var g = getContext("2d"); g.reset()
            var k = root.k, cx = width / 2, cy = height / 2
            var level = root.muted ? 0 : Math.max(0, Math.min(1, root.live))
            var glowR = (Theme.clean ? 40 : 39) * k
            var strength = Theme.clean ? 0.04 + 0.10 * level : (root.muted ? 0.06 : 0.10 + 0.22 * level)
            var rg = g.createRadialGradient(cx, cy, 0, cx, cy, glowR)
            var c = Qt.color(root.shown)
            rg.addColorStop(0, Qt.rgba(c.r, c.g, c.b, strength)); rg.addColorStop(1, Qt.rgba(c.r, c.g, c.b, 0))
            if (!Theme.reduce) { g.fillStyle = rg; g.beginPath(); g.arc(cx, cy, glowR, 0, 2 * Math.PI); g.fill() }
            if (level <= 0.004) return
            if (Theme.clean) {
                g.lineCap = "round"; g.lineWidth = 3 * k
                g.strokeStyle = level > 0.97 ? Theme.mute : Qt.rgba(c.r, c.g, c.b, 0.55)
                g.beginPath(); g.arc(cx, cy, 40 * k, root.rad(0), root.rad(level)); g.stroke()
                return
            }
            var count = Math.round(level * 40), zero = Math.floor(Theme.normalAt * 40)
            g.lineWidth = 2.4 * k
            for (var i = 0; i < count; i++) {
                var q = (i + 0.5) / 40, u = root.pt(43 * k, q), v = root.pt(51 * k, q)
                g.strokeStyle = i >= zero ? Theme.mute : root.shown
                g.beginPath(); g.moveTo(u[0], u[1]); g.lineTo(v[0], v[1]); g.stroke()
            }
        }
    }
    // where it is set: the arc, the needle and its bead (Console); the arc and the silver bead (Clean)
    Canvas {
        id: setLayer
        anchors.fill: parent
        renderStrategy: Canvas.Cooperative
        onPaint: {
            var g = getContext("2d"); g.reset()
            var k = root.k, cx = width / 2, cy = height / 2, p = root.pos
            if (Theme.clean) {
                g.lineCap = "round"; g.lineWidth = 6 * k
                if (p > 0.001) {
                    var c = Qt.color(root.shown)
                    g.strokeStyle = Qt.rgba(c.r, c.g, c.b, root.muted ? 0.75 : 1)
                    g.beginPath(); g.arc(cx, cy, 48 * k, root.rad(0), root.rad(p)); g.stroke()
                    if (p > Theme.normalAt + 0.002 && !root.muted) {
                        g.strokeStyle = Theme.warn
                        g.beginPath(); g.arc(cx, cy, 48 * k, root.rad(Theme.normalAt), root.rad(p)); g.stroke()
                    }
                }
                var d = root.pt(48 * k, p)
                root.bead(g, d[0], d[1], 5.6 * k)
                return
            }
            var rArc = 39 * k
            var mark = root.linked && !root.muted ? Theme.text : root.shown
            if (p > 0.004) {
                var mc = Qt.color(mark)
                if (!Theme.reduce) {
                    g.lineWidth = 5 * k; g.strokeStyle = Qt.rgba(mc.r, mc.g, mc.b, 0.25)
                    g.beginPath(); g.arc(cx, cy, rArc, root.rad(0), root.rad(p)); g.stroke()
                }
                g.lineWidth = 2.2 * k; g.strokeStyle = mark
                if (root.muted) g.setLineDash([3, 2])
                g.beginPath(); g.arc(cx, cy, rArc, root.rad(0), root.rad(p)); g.stroke()
                g.setLineDash([])
                if (p > Theme.normalAt + 0.002 && !root.muted) {
                    g.lineWidth = 2.6 * k; g.strokeStyle = Theme.warn
                    g.beginPath(); g.arc(cx, cy, rArc, root.rad(Theme.normalAt), root.rad(p)); g.stroke()
                }
            }
            var s = root.pt(rArc - 3 * k, p), t = root.pt(58 * k, p)
            var lin = g.createLinearGradient(s[0], s[1], t[0], t[1])
            lin.addColorStop(0, "#969ca8"); lin.addColorStop(0.5, "#f6f8fc"); lin.addColorStop(1, "#aab0bc")
            g.lineCap = "round"; g.lineWidth = 1.7 * k; g.strokeStyle = lin
            g.beginPath(); g.moveTo(s[0], s[1]); g.lineTo(t[0], t[1]); g.stroke()
            var sc = Qt.color(root.shown)
            if (!Theme.reduce) { g.fillStyle = Qt.rgba(sc.r, sc.g, sc.b, 0.35); g.beginPath(); g.arc(t[0], t[1], 4.5 * k, 0, 2 * Math.PI); g.fill() }
            root.bead(g, t[0], t[1], 2.9 * k)
        }
    }
    Readout {
        anchors.fill: parent
        visible: root.showsReadout
        style: root.showsReadout ? root.readout : ""
        level: root.live
        color: root.color
        light: Theme.mixTextColor(root.color === Theme.cast ? "stream" : "monitor")
        box: Qt.rect(root.width / 2 - 28 * root.k, root.height / 2 + 12 * root.k, 56 * root.k, 17.5 * root.k)
        fieldRadius: 30 * root.k
    }
    Column {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: Theme.clean ? -2 * root.k : (root.showsReadout ? -11 * root.k : -4 * root.k)
        spacing: 0
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.muted ? Theme.cased("Muted") : Theme.levelUnits === "db" ? Theme.dbText(root.db) : Theme.levelText(root.db)
            color: root.muted ? (root.muteColor === Theme.mute ? Theme.muteText : Theme.text2) : Theme.text
            font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily
            font.pixelSize: (root.muted ? 13 : (Theme.clean ? 21 : 20)) * root.k
            font.weight: Font.DemiBold
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: !root.muted && Theme.levelUnits === "both"
            text: Theme.cased(Theme.dbText(root.db))
            color: Theme.dim
            font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily
            font.pixelSize: Math.max(10, 9 * root.k)
        }
    }
    Rectangle {   // the keyboard's focus mark
        anchors.centerIn: parent
        width: 120 * root.k - 2; height: width; radius: width / 2
        color: "transparent"; border.color: Theme.text; border.width: 1
        visible: root.activeFocus && focusByKeys
        property bool focusByKeys: false
    }

    onDbChanged: setLayer.requestPaint()
    onLiveChanged: liveLayer.requestPaint()
    onMutedChanged: { base.requestPaint(); liveLayer.requestPaint(); setLayer.requestPaint() }
    onLinkedChanged: setLayer.requestPaint()
    onShownChanged: { liveLayer.requestPaint(); setLayer.requestPaint() }
    onWidthChanged: { base.requestPaint(); liveLayer.requestPaint(); setLayer.requestPaint() }
    onHeightChanged: { base.requestPaint(); liveLayer.requestPaint(); setLayer.requestPaint() }
    Connections {
        target: Theme
        function onLookChanged() { base.requestPaint(); liveLayer.requestPaint(); setLayer.requestPaint() }
        function onReduceChanged() { liveLayer.requestPaint(); setLayer.requestPaint() }
    }

    // drag up or down; the wheel; the arrow keys (Shift: fine steps)
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.SizeVerCursor
        property real startY: 0
        property real startPos: 0
        onPressed: function(e) { startY = e.y; startPos = root.pos; root.forceActiveFocus() }
        onPositionChanged: function(e) { if (pressed) root.moved(Theme.posToDb(startPos + (startY - e.y) / 220)) }
        onWheel: function(w) { root.moved(Math.max(Theme.minDb, Math.min(Theme.maxDb, root.db + (w.angleDelta.y > 0 ? 1 : -1)))) }
    }
    Keys.onUpPressed: function(e) { root.moved(Math.min(Theme.maxDb, root.db + ((e.modifiers & Qt.ShiftModifier) ? 0.1 : 1))) }
    Keys.onDownPressed: function(e) { root.moved(Math.max(Theme.minDb, root.db - ((e.modifiers & Qt.ShiftModifier) ? 0.1 : 1))) }
}
