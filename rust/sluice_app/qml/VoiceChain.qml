// SPDX-License-Identifier: GPL-3.0-or-later
// The voice chain: the microphone's effects as modules, and under them your voice as one bar: IN fills from the left, OUT
// from the right, and they meet in the middle only at full scale (amber, then red, as they get there), the levels in dB at
// the ends. (ui_console.ChainStage in the Python window.)
import QtQuick
import Sluice

Item {
    id: root
    property var effects: []
    property real inDb: -90
    property real outDb: -90
    property bool muted: false
    property color tint: Theme.live
    property var activity: ({})    // per effect: dB it takes off now (the engine's, 0 or less)
    signal openEffects()
    readonly property real floorDb: -48
    function frac(db) { return Math.max(0, Math.min(1, (db - floorDb) / -floorDb)) }
    function dbWords(db) { return db <= -89 ? "−∞" : Math.round(db).toString().replace("-", "−") }

    // how hard an effect works with this level coming into it (ui_console.effect_state)
    function param(e, key, fallback) { var v = e.params ? e.params[key] : undefined; return v === undefined ? fallback : v }
    // (0.15.0-beta.22: the gate, compressor and limiter say what the engine says they do now. They used to be worked out from
    // the microphone's raw level, before Gain and the reducers, so the gate said "Open · talking" while nothing came out.
    // The worked-out guess is kept for when there is no engine: the demo.)
    function taken(e) { var a = root.activity[e.id]; return a === undefined ? undefined : Math.max(0, -a) }
    function state(e, level) {
        if (e.bypass) return { work: 0, taken: 0, value: "Off" }
        var real = taken(e)
        switch (e.type) {
        case "noise_gate":
            var depth = Math.max(1, param(e, "depth_db", 24))
            var open = real !== undefined ? real < depth / 2 : level > param(e, "threshold_db", -40)
            return open ? { work: 1, taken: 0, value: "Open · talking" } : { work: 0, taken: depth, value: "Closed" }
        case "compressor":
            var gr = real !== undefined ? real : Math.max(0, (level - param(e, "threshold_db", -18)) * (1 - 1 / Math.max(1, param(e, "ratio", 3))))
            return { work: Math.min(1, gr / 12), taken: gr, value: "−" + gr.toFixed(1) + " dB" }
        case "limiter":
            var ceiling = param(e, "threshold_db", -2), over = real !== undefined ? real : Math.max(0, level - ceiling)
            return { work: Math.min(1, over / 6), taken: over, value: ceiling.toFixed(1).replace("-", "−") + " dB" }
        case "eq":
            var lo = param(e, "low_db", -2), mid = param(e, "mid_db", -4), hi = param(e, "high_db", 1)
            var f = function(x) { return (x >= 0 ? "+" : "−") + Math.abs(Math.round(x)) }
            return { work: Math.min(1, (Math.abs(lo) + Math.abs(mid) + Math.abs(hi)) / 18), taken: 0, value: f(lo) + " / " + f(hi) }
        case "deesser":
            return { work: 0, taken: 0, value: "−" + Math.round(param(e, "reduction_db", 6)) + " dB" }
        case "noise_reducer":
            if (param(e, "ai", 0) >= 0.5) return { work: 0.4, taken: 0.5, value: "AI" }
        }
        return { work: 0.4, taken: 0.5, value: "On" }
    }
    readonly property bool gateClosed: {
        for (var i = 0; i < effects.length; i++)
            if (effects[i].type === "noise_gate" && !effects[i].bypass && state(effects[i], inDb).value === "Closed") return true
        return false
    }
    readonly property int fit: Math.max(1, Math.floor((width - 36 - 44 - 12) / 98))
    readonly property var shownEffects: effects.slice(0, Math.min(effects.length, fit))

    Row {
        id: modules
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        spacing: 6
        readonly property real moduleWidth: Math.max(92, (width - spacing * (root.shownEffects.length + 1) - 36 - (root.effects.length > root.shownEffects.length ? 50 : 0)) / Math.max(1, root.shownEffects.length))
        Repeater {
            model: root.shownEffects
            ChainModule {
                width: modules.moduleWidth
                required property var modelData
                property var st: root.state(modelData, root.inDb)
                name: modelData.name
                value: st.value
                work: modelData.type === "deesser" && !modelData.bypass ? Math.min(1, -(root.activity[modelData.id] || 0) / Math.max(1, root.param(modelData, "reduction_db", 6))) : st.work
                on: !modelData.bypass
                muted: root.muted
                tint: root.tint
                onClicked: root.openEffects()
            }
        }
        HudButton {
            visible: root.effects.length > root.shownEffects.length
            text: "+" + (root.effects.length - root.shownEffects.length)
            width: 44; height: 86
            onClicked: root.openEffects()
        }
        HudButton { text: "+"; width: 36; height: 86; tone: Theme.listen; onClicked: root.openEffects() }
    }

    // the bar
    Item {
        id: bar
        anchors.left: parent.left; anchors.right: parent.right
        y: modules.y + 86 + 1
        height: 30
        readonly property real midY: 23
        readonly property string inWords: Theme.clean ? "In · your microphone" : "IN · YOUR MIC"
        readonly property string outWords: Theme.clean ? "What people hear · Out" : "WHAT PEOPLE HEAR · OUT"
        // the words and both numbers ("−60" at their widest), with a gap between the two sides
        readonly property bool wordsFit: wordsWidth.advanceWidth + numberWidth.advanceWidth * 2 + 12 + 40 <= width - 8
        TextMetrics { id: wordsWidth; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(Theme.clean ? 11 : 10); font.weight: Theme.clean ? Font.DemiBold : Font.Medium; text: bar.inWords + bar.outWords }
        TextMetrics { id: numberWidth; font.family: Theme.monoFamily; font.pixelSize: Theme.px(10); text: "−60" }
        readonly property real gh: 14
        Item {   // the rendered groove, cut so its slot is the bar's width
            id: rail
            x: (parent.width - width) / 2
            y: bar.midY - height / 2
            width: (parent.width - 8) * 18 / 17.2
            height: bar.gh * 1.6 / 0.84
            // its left half twice, the second mirrored (0.15.0-beta.22). The picture was lit by one light, right for a round
            // dial but not for something eighteen times as long as it is high: from about two thirds along, its shading
            // turned round and the groove looked flat and dark on the right.
            Repeater {
                model: 2
                Image {
                    required property int index
                    x: index * rail.width / 2
                    width: rail.width / 2; height: rail.height
                    source: Theme.dataDir ? Theme.look_("chain_rail") : ""
                    sourceClipRect: Qt.rect(0, 0, 600, 107)
                    mirror: index === 1
                    smooth: true
                }
            }
        }
        Canvas {
            id: fills
            anchors.fill: parent
            onPaint: {
                var g = getContext("2d"); g.reset()
                var left = 8, right = width - 8, h = bar.gh * 0.48, top = bar.midY - h / 2
                var half = (right - left) / 2, cx = (left + right) / 2
                var ends = [[left, root.muted ? 0 : root.frac(root.inDb), 1], [right, root.muted ? 0 : root.frac(root.outDb), -1]]
                for (var i = 0; i < 2; i++) {
                    var edge = ends[i][0], fr = ends[i][1], dir = ends[i][2]
                    if (fr <= 0.005) continue
                    var len = half * fr
                    var gr = g.createLinearGradient(edge, 0, cx, 0)
                    gr.addColorStop(0, root.tint); gr.addColorStop(0.84, root.tint); gr.addColorStop(0.9, Theme.warn)
                    gr.addColorStop(0.97, Theme.mute); gr.addColorStop(1, Theme.mute)
                    var x0 = dir > 0 ? edge : edge - len
                    g.fillStyle = gr
                    g.globalAlpha = 0.3; g.fillRect(x0, top - 2.5, len, h + 5); g.globalAlpha = 1
                    g.beginPath()
                    var r = h / 2
                    g.moveTo(x0 + r, top); g.lineTo(x0 + len - r, top); g.arc(x0 + len - r, top + r, r, -Math.PI / 2, Math.PI / 2)
                    g.lineTo(x0 + r, top + h); g.arc(x0 + r, top + r, r, Math.PI / 2, 3 * Math.PI / 2); g.fill()
                }
                var lin = g.createLinearGradient(cx, bar.midY - bar.gh * 0.62, cx, bar.midY + bar.gh * 0.62)
                lin.addColorStop(0, "#969ca8"); lin.addColorStop(0.5, "#f6f8fc"); lin.addColorStop(1, "#aab0bc")
                g.strokeStyle = lin; g.lineWidth = 1.4
                g.beginPath(); g.moveTo(cx, bar.midY - bar.gh * 0.62); g.lineTo(cx, bar.midY + bar.gh * 0.62); g.stroke()
            }
        }
        Row {
            x: 4; y: bar.midY - bar.gh / 2 - 17 + 1
            spacing: 6
            // (0.15.0-beta.22: what each half is, in words, when there is room for them beside the numbers)
            Text { text: bar.wordsFit ? bar.inWords : Theme.cased("In"); color: Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(Theme.clean ? 11 : 10); font.weight: Theme.clean ? Font.DemiBold : Font.Medium }
            Text { text: root.muted ? "−∞" : root.dbWords(root.inDb); color: Theme.text2; font.family: Theme.monoFamily; font.pixelSize: Theme.px(10)}
        }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 4
            y: bar.midY - bar.gh / 2 - 17 + 1
            spacing: 6
            Text { text: root.muted ? "−∞" : root.dbWords(root.outDb); color: Theme.text2; font.family: Theme.monoFamily; font.pixelSize: Theme.px(10)}
            Text { text: bar.wordsFit ? bar.outWords : Theme.cased("Out"); color: Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(Theme.clean ? 11 : 10); font.weight: Theme.clean ? Font.DemiBold : Font.Medium }
        }
        Text {   // the gate closed between words: why the right half is empty
            x: bar.width * 0.75 - width / 2; y: bar.midY - height / 2
            visible: root.gateClosed && !root.muted && root.frac(root.outDb) < 0.2
            text: Theme.cased("gate closed")
            color: Theme.dim; opacity: 0.7
            font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(9); font.letterSpacing: Theme.clean ? 0 : 1
        }
        Accessible.role: Accessible.Indicator
        Accessible.name: "Your voice: in " + root.dbWords(root.inDb) + " dB, out " + root.dbWords(root.outDb) + " dB"
    }
    // (0.15.0-beta.22: drawn again only when a fill's end moves by a pixel or more, not for every reading)
    property string fillsShown: ""
    function fillsMoved() {
        var px = Math.max(1, (width - 16) / 2)
        var key = Math.round(frac(inDb) * px) + "/" + Math.round(frac(outDb) * px) + "/" + gateClosed
        if (key !== fillsShown) { fillsShown = key; fills.requestPaint() }
    }
    onInDbChanged: fillsMoved()
    onOutDbChanged: fillsMoved()
    onMutedChanged: fills.requestPaint()
    onWidthChanged: fills.requestPaint()
    Connections { target: Theme; function onLookChanged() { fills.requestPaint() } }
    implicitHeight: 86 + 31
}
