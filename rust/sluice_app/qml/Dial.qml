// SPDX-License-Identifier: GPL-3.0-or-later
// A mix's dial in either look (ui_dial.Dial in the Python window), with the 0.15.0-beta.16 depth and silver.
//   Console: a rendered well and raised bezel, 40 segments lit by the sound, the set level as an arc with a polished
//   silver needle and bead, a brushed silver lip on the bezel.
//   Clean: a rendered dip with the arc in a soft channel (silver rim), the level as a smooth arc with a silver bead, the
//   sound as a brighter inner arc. (No coloured glow in the middle since 0.15.0-beta.19.)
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
    property bool editing: false     // typing a level (Enter or a right-click)
    property string readout: ""     // the Console look's readout style under the number ("" for none)
    readonly property bool showsReadout: !Theme.clean && readout !== ""
    signal moved(real db)
    // (0.15.0-beta.22) While you drag or turn it, the dial shows its own number at once and tells the mixer it is held, so
    // the sound follows at once and the settings are saved once, when you let go (see HOLD in mixer.rs).
    property var mixer: null
    property real heldDb: NaN          // the level while held
    property real outsideHeld: NaN     // a linked dial's level while that one is held
    readonly property real shownDb: !isNaN(heldDb) ? heldDb : !isNaN(outsideHeld) ? outsideHeld : db
    property bool holding: false
    signal held(bool on)
    function begin() { if (!holding) { holding = true; if (mixer) mixer.hold(true); held(true) } }
    function finish() {
        if (!holding) return
        holding = false
        if (mixer) mixer.hold(false)   // (saves and shows the change: db is the new level before heldDb lets go)
        heldDb = NaN
        held(false)
    }
    function setHeld(v) { begin(); heldDb = v; moved(v) }
    Component.onDestruction: finish()
    implicitWidth: 120
    implicitHeight: 120
    activeFocusOnTab: true
    Accessible.role: Accessible.Dial
    Accessible.name: caption + " level"
    Accessible.description: muted ? "muted" : Theme.levelText(shownDb)

    readonly property real side: Math.min(width, height)
    readonly property real k: side / 120
    readonly property color shown: muted ? muteColor : color
    readonly property real pos: Theme.dbToPos(shownDb)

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
            // (no coloured glow in the middle any more, 0.15.0-beta.19: the ring shows the sound)
            var c = Qt.color(root.shown)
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
        }
    }
    // the needle (Console), drawn once pointing at the bottom of the scale and turned to the level (0.15.0-beta.22: it was
    // drawn again for every step of a drag, with the arc)
    Canvas {
        id: needle
        anchors.fill: parent
        visible: !Theme.clean
        renderStrategy: Canvas.Cooperative
        rotation: 270 * root.pos
        onPaint: {
            var g = getContext("2d"); g.reset()
            if (Theme.clean) return
            var k = root.k
            var s = root.pt(36 * k, 0), t = root.pt(58 * k, 0)
            var lin = g.createLinearGradient(s[0], s[1], t[0], t[1])
            lin.addColorStop(0, "#969ca8"); lin.addColorStop(0.5, "#f6f8fc"); lin.addColorStop(1, "#aab0bc")
            g.lineCap = "round"; g.lineWidth = 1.7 * k; g.strokeStyle = lin
            g.beginPath(); g.moveTo(s[0], s[1]); g.lineTo(t[0], t[1]); g.stroke()
        }
    }
    // the bead at the needle's tip (Console) or the arc's end (Clean): drawn once and moved, so its light stays top left
    Canvas {
        id: beadLayer
        readonly property real r: (Theme.clean ? 5.6 : 2.9) * root.k
        readonly property real glow: Theme.clean ? 0 : 4.5 * root.k
        readonly property var at: root.pt((Theme.clean ? 48 : 58) * root.k, root.pos)
        width: Math.ceil(2 * Math.max(r * 1.3, glow)) + 4; height: width
        x: at[0] - width / 2; y: at[1] - height / 2
        renderStrategy: Canvas.Cooperative
        onPaint: {
            var g = getContext("2d"); g.reset()
            var c = width / 2
            var sc = Qt.color(root.shown)
            if (glow > 0 && !Theme.reduce) { g.fillStyle = Qt.rgba(sc.r, sc.g, sc.b, 0.35); g.beginPath(); g.arc(c, c, glow, 0, 2 * Math.PI); g.fill() }
            root.bead(g, c, c, r)
        }
    }
    Readout {
        // only as large as the strip it draws in (0.15.0-beta.22: it covered the whole dial, so 15 times a second every dial
        // cleared and sent a picture eleven times the size; the readouts were most of what the window cost). Style L, the
        // code rain, fills the dial's centre and keeps the whole dial.
        readonly property bool wholeDial: root.readout === "L"
        readonly property real margin: 5 * root.k
        readonly property rect strip: Qt.rect(root.width / 2 - 28 * root.k, root.height / 2 + 12 * root.k, 56 * root.k, 17.5 * root.k)
        x: wholeDial ? 0 : strip.x - margin
        y: wholeDial ? 0 : strip.y - margin
        width: wholeDial ? root.width : strip.width + 2 * margin
        height: wholeDial ? root.height : strip.height + 2 * margin
        visible: root.showsReadout
        style: root.showsReadout ? root.readout : ""
        level: root.live
        color: root.color
        light: Theme.mixTextColor(root.color === Theme.cast ? "stream" : "monitor")
        box: wholeDial ? strip : Qt.rect(margin, margin, strip.width, strip.height)
        fieldRadius: 30 * root.k
    }
    Column {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: Theme.clean ? -2 * root.k : (root.showsReadout ? -11 * root.k : -4 * root.k)
        spacing: 0
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.muted ? Theme.cased("Muted") : Theme.levelUnits === "db" ? Theme.dbText(root.shownDb) : Theme.levelText(root.shownDb)
            color: root.muted ? (root.muteColor === Theme.mute ? Theme.muteText : Theme.text2) : Theme.text
            font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily
            font.pixelSize: (root.muted ? 13 : (Theme.clean ? 21 : 20)) * root.k
            font.weight: Font.DemiBold
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: !root.muted && Theme.levelUnits === "both"
            text: Theme.cased(Theme.dbText(root.shownDb))
            color: Theme.dim
            font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily
            font.pixelSize: Math.max(10, 9 * root.k)
        }
    }
    Rectangle {   // the keyboard's focus mark
        anchors.centerIn: parent
        width: 120 * root.k - 2; height: width; radius: width / 2
        color: "transparent"; border.color: Theme.text; border.width: 1
        visible: root.activeFocus && root.focusByKeys
    }
    // Whether the focus came from the keyboard (Tab, or a key pressed on the dial): only then is the mark shown, not after
    // a click. (0.15.0-beta.26: until now nothing set it, so the mark never showed. Qt 6.4 has no focusReason, so the
    // click says so itself.)
    property bool focusByKeys: false
    property bool focusByMouse: false
    onActiveFocusChanged: { if (activeFocus) focusByKeys = !focusByMouse; focusByMouse = false }

    onShownDbChanged: setLayer.requestPaint()
    // (0.15.0-beta.22) the sound's ring is drawn again only when what it shows changes: in the Console look one of its 40
    // segments, in the Clean look a step of half a percent. It used to be drawn again for every reading, 30 times a second
    // for every dial, whether anything on it changed or not.
    property int liveShown: -1
    onLiveChanged: {
        var level = muted ? 0 : Math.max(0, Math.min(1, live))
        var shown = level <= 0.004 ? 0 : Theme.clean ? Math.round(level * 200) : Math.round(level * 40)
        if (shown !== liveShown) { liveShown = shown; liveLayer.requestPaint() }
    }
    onMutedChanged: { base.requestPaint(); liveLayer.requestPaint(); setLayer.requestPaint() }
    function paintFixed() { needle.requestPaint(); beadLayer.requestPaint() }
    onLinkedChanged: setLayer.requestPaint()
    onShownChanged: { liveLayer.requestPaint(); setLayer.requestPaint(); paintFixed() }
    onWidthChanged: { base.requestPaint(); liveLayer.requestPaint(); setLayer.requestPaint(); paintFixed() }
    onHeightChanged: { base.requestPaint(); liveLayer.requestPaint(); setLayer.requestPaint(); paintFixed() }
    Connections {
        target: Theme
        function onLookChanged() { base.requestPaint(); liveLayer.requestPaint(); setLayer.requestPaint(); root.paintFixed() }
        function onReduceChanged() { liveLayer.requestPaint(); setLayer.requestPaint(); root.paintFixed() }
    }

    // drag up or down; the wheel; the arrow keys (Shift: fine steps)
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.SizeVerCursor
        // (the cards sit in a page that scrolls: without this, a drag up or down on a dial scrolled the page instead and the
        // dial did not move, 0.15.0-beta.20)
        preventStealing: true
        property real startY: 0
        property real startPos: 0
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onPressed: function(e) { startY = e.y; startPos = root.pos; root.focusByMouse = !root.activeFocus; root.forceActiveFocus(); root.focusByKeys = false; if (e.button === Qt.RightButton) root.typeLevel(); else root.begin() }
        onReleased: root.finish()
        onCanceled: root.finish()
        onDoubleClicked: function(e) { if (e.button === Qt.LeftButton) root.moved(0) }
        onPositionChanged: function(e) { if (pressed && pressedButtons & Qt.LeftButton) root.setHeld(Theme.posToDb(startPos + (startY - e.y) / 220)) }
        // one notch is one step of the number shown (see stepped below). Smooth-scrolling wheels and touchpads send a notch as many
        // small steps, which used to move a dB each; they are added up here. The level the steps start from is kept
        // until the change has come back, so quick notches are not lost or doubled.
        property real rest: 0
        property real target: NaN
        onWheel: function(w) {
            w.accepted = true                     // (the page behind does not scroll while the dial turns)
            rest += w.angleDelta.y !== 0 ? w.angleDelta.y : w.pixelDelta.y * 4
            var notches = rest > 0 ? Math.floor(rest / 120) : Math.ceil(rest / 120)
            if (notches === 0) return
            rest -= notches * 120
            target = root.stepped(isNaN(target) ? root.shownDb : target, notches, false)
            settle.restart()
            root.setHeld(target)
        }
        // (the wheel stopped: saved, and the next turn starts from the saved level)
        Timer { id: settle; interval: 400; onTriggered: { root.finish(); parent.target = NaN; parent.rest = 0 } }
    }
    // Home puts it back to 0 dB; Enter (or a right-click) lets you type a level: "-6" or "-6 dB" in dB, "80%" in percent
    // (0.15.0-beta.19: the README promised these, but the Rust dial had lost them)
    Keys.onPressed: function(e) {
        root.focusByKeys = true
        if (e.key === Qt.Key_Home) { root.moved(0); e.accepted = true }
        else if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && !root.editing) { root.typeLevel(); e.accepted = true }
    }
    function typeLevel() { typing.text = Theme.levelUnits === "percent" ? Theme.levelText(root.db) : (Math.round(root.db * 10) / 10).toString(); root.editing = true; typing.selectAll(); typing.forceActiveFocus() }
    function typed(text) {
        var t = text.trim().toLowerCase(), v = parseFloat(t.replace("db", "").replace("%", "").replace("−", "-"))
        if (!isNaN(v)) root.moved(Math.max(Theme.minDb, Math.min(Theme.maxDb, t.indexOf("%") >= 0 ? Theme.pctToDb(v) : v)))
        root.editing = false
        root.forceActiveFocus()
    }
    Rectangle {
        visible: root.editing
        anchors.centerIn: parent
        width: 76 * root.k; height: 26 * root.k; radius: Theme.clean ? 6 : 0
        color: Theme.clean ? "#2a2d35" : "#0e1218"; border.color: Theme.accent
        z: 5
        TextInput {
            id: typing
            anchors.fill: parent; anchors.margins: 4
            horizontalAlignment: TextInput.AlignHCenter; verticalAlignment: TextInput.AlignVCenter
            color: Theme.text; selectionColor: Theme.listen; font.family: Theme.monoFamily; font.pixelSize: 14 * root.k
            onAccepted: root.typed(text)
            onActiveFocusChanged: if (!activeFocus) root.editing = false
            Keys.onEscapePressed: { root.editing = false; root.forceActiveFocus() }
            Accessible.name: root.caption + " level: type a number of dB, or a percentage"
        }
    }
    // One step of the wheel or an arrow key moves the number you see by one (0.15.0-beta.20; beta.19 moved 1 dB, which is
    // about 4% near 100%): 1% when the dial shows percent, 1 dB when it shows dB (Settings › Look › Show levels as).
    // Shift: a fine step of 0.1 dB.
    function stepped(fromDb, steps, fine) {
        var to
        if (fine) to = Math.round(fromDb * 10) / 10 + 0.1 * steps
        else if (Theme.levelUnits === "db") to = Math.round(fromDb) + steps
        else {
            var pct = Math.round(Theme.dbToPct(fromDb)) + steps
            var lowest = Math.round(Theme.dbToPct(Theme.minDb + 0.001)) + 1   // (just above silence, 0%, is 11%)
            if (pct < lowest) to = steps > 0 ? Theme.pctToDb(lowest) : Theme.minDb
            else to = Theme.pctToDb(Math.min(pct, Math.floor(Theme.dbToPct(Theme.maxDb))))
        }
        return Math.max(Theme.minDb, Math.min(Theme.maxDb, to))
    }
    Keys.onUpPressed: function(e) { root.focusByKeys = true; root.moved(root.stepped(root.db, 1, (e.modifiers & Qt.ShiftModifier) !== 0)) }
    Keys.onDownPressed: function(e) { root.focusByKeys = true; root.moved(root.stepped(root.db, -1, (e.modifiers & Qt.ShiftModifier) !== 0)) }
}
