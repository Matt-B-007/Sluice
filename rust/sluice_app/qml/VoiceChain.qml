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
    property var activity: ({})    // per effect: dB it takes off now (the engine's), for the de-esser's arc
    signal openEffects()
    readonly property real floorDb: -48
    function frac(db) { return Math.max(0, Math.min(1, (db - floorDb) / -floorDb)) }
    function dbWords(db) { return db <= -89 ? "−∞" : Math.round(db).toString().replace("-", "−") }

    // how hard an effect works with this level coming into it (ui_console.effect_state)
    function param(e, key, fallback) { var v = e.params ? e.params[key] : undefined; return v === undefined ? fallback : v }
    function state(e, level) {
        if (e.bypass) return { work: 0, taken: 0, value: "Off" }
        switch (e.type) {
        case "noise_gate":
            return level > param(e, "threshold_db", -40) ? { work: 1, taken: 0, value: "Open · talking" } : { work: 0, taken: param(e, "depth_db", 24), value: "Closed" }
        case "compressor":
            var gr = Math.max(0, (level - param(e, "threshold_db", -18)) * (1 - 1 / Math.max(1, param(e, "ratio", 3))))
            return { work: Math.min(1, gr / 12), taken: gr, value: "−" + gr.toFixed(1) + " dB" }
        case "limiter":
            var ceiling = param(e, "threshold_db", -2), over = Math.max(0, level - ceiling)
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
        readonly property real gh: 14
        Image {   // the rendered groove, cut so its slot is the bar's width
            x: (parent.width - width) / 2
            y: bar.midY - height / 2
            width: (parent.width - 8) * 18 / 17.2
            height: bar.gh * 1.6 / 0.84
            source: Theme.dataDir ? Theme.look_("chain_rail") : ""
            smooth: true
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
            Text { text: Theme.clean ? "In" : "IN"; color: Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(Theme.clean ? 11 : 10); font.weight: Theme.clean ? Font.DemiBold : Font.Medium }
            Text { text: root.muted ? "−∞" : root.dbWords(root.inDb); color: Theme.text2; font.family: Theme.monoFamily; font.pixelSize: Theme.px(10)}
        }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 4
            y: bar.midY - bar.gh / 2 - 17 + 1
            spacing: 6
            Text { text: root.muted ? "−∞" : root.dbWords(root.outDb); color: Theme.text2; font.family: Theme.monoFamily; font.pixelSize: Theme.px(10)}
            Text { text: Theme.clean ? "Out" : "OUT"; color: Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(Theme.clean ? 11 : 10); font.weight: Theme.clean ? Font.DemiBold : Font.Medium }
        }
        Accessible.role: Accessible.Indicator
        Accessible.name: "Your voice: in " + root.dbWords(root.inDb) + " dB, out " + root.dbWords(root.outDb) + " dB"
    }
    onInDbChanged: fills.requestPaint()
    onOutDbChanged: fills.requestPaint()
    onMutedChanged: fills.requestPaint()
    onWidthChanged: fills.requestPaint()
    Connections { target: Theme; function onLookChanged() { fills.requestPaint() } }
    implicitHeight: 86 + 31
}
