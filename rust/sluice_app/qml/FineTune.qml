// SPDX-License-Identifier: GPL-3.0-or-later
// Fine-tune my voice (0.16.0-beta.10, once Voice › Advanced): every setting behind the side panel's four, in the mixer's place with
// the panel still beside it. Each part has a switch, a slider and its number (double-click it to type), and an ear: hear
// only that part (the line at the bottom says so while it is on). A coral dot marks what moved since the style or room was
// chosen, and each group has Reset. The safety limit can be moved but not switched off. For another channel: its effects.
import QtQuick
import QtQuick.Controls
import Sluice

FocusScope {
    id: root
    property var win: null
    property var channel: null
    property bool forMic: true               // (0.16.0-beta.2) the mic's channel (else a channel's "Its effects")
    readonly property var mixer: win.mixer
    readonly property var settings: win.settings
    readonly property string solo: win.solo
    readonly property var voice: { win.settingsTick; again; return channel ? JSON.parse(mixer.voice(channel.id) || "{}") : ({}) }
    readonly property var mine: { win.settingsTick; again; return channel ? (JSON.parse(mixer.presets(channel.id) || "{}").mine || []) : [] }
    property int again: 0                    // (bumped when a style of yours is saved or deleted)
    property bool comparing: false
    signal closed()
    signal soloRequested(string effectId)
    readonly property var effects: channel ? (channel.effects || []) : []
    function effect(type) { return effects.find(function(e) { return e.type === type }) || null }
    function on(type) { var e = effect(type); return e !== null && !e.bypass }
    // (as effects.BUILTINS: each value's range and where it starts)
    readonly property var specs: ({
        "noise_gate.threshold_db": [-80, 0, -40], "noise_reducer.reduction_db": [0, 24, 12], "echo_reducer.reduction_db": [0, 20, 9],
        "highpass.cutoff_frequency_hz": [20, 500, 100], "deesser.reduction_db": [0, 12, 6], "compressor.ratio": [1, 20, 3],
        "compressor.threshold_db": [-60, 0, -18], "limiter.threshold_db": [-20, 0, -2], "gain.gain_db": [-24, 24, 0],
        "eq.low_db": [-15, 15, -2], "eq.mid_db": [-15, 15, -4], "eq.high_db": [-15, 15, 1] })
    function value(type, key) {
        var e = effect(type), spec = specs[type + "." + key]
        return e && e.params && e.params[key] !== undefined ? e.params[key] : (spec ? spec[2] : 0)
    }
    function edit(op, args) { return mixer.edit(op, JSON.stringify(args)) }
    function ensure(type) { var e = effect(type); return e ? e.id : edit("add_effect", [channel.id, type]) }
    function setOn(type, wanted) {
        if (!channel) return
        var e = effect(type)
        if (!e) { if (wanted) edit("add_effect", [channel.id, type]) }
        else mixer.set_effect_bypass(channel.id, e.id, !wanted)
    }
    function setValue(type, key, v) { if (!channel) return; var id = ensure(type); if (id) edit("set_effect_param", [channel.id, id, key, v]) }
    function changed(types) { if (!forMic) return false; var c = voice.changed || []; return types.some(function(t) { return c.indexOf(t) >= 0 }) }
    function signed(v) { return (v > 0 ? "+" : "") + v.toFixed(1).replace("-", "−") + " dB" }

    // a group: its name, Reset when something in it moved, its parts
    component Group: Rectangle {
        id: group
        property string title: ""
        property var types: []
        property bool hasSwitch: false
        default property alias parts: inside.data
        width: parent ? parent.width : 400
        height: inside.y + inside.height + 6
        radius: 11; color: Theme.group; border.color: "#12ffffff"
        Words { x: 16; y: 12; text: group.title; weight: 2 }
        HudButton {
            visible: group.types.length > 0 && root.changed(group.types)
            flat: true; height: 24; fontSize: 12; text: "Reset"; tone: Theme.stream
            anchors.right: parent.right; anchors.rightMargin: group.hasSwitch ? 60 : 12; y: 9
            onClicked: root.edit("restore_base", [root.channel.id, group.types])
            Accessible.name: "Reset " + group.title.toLowerCase()
        }
        Column { id: inside; x: 16; y: 40; width: parent.width - 32 }
    }
    // a part: its switch, its name, a slider with its number, the ear and the mark that it moved
    component Part: Item {
        id: part
        property string type: ""
        property string key: ""
        property string label: ""
        property string unit: "dB"
        property real step: 1
        property int decimals: 0
        property bool centred: false
        property bool hasSwitch: true
        property bool locked: false
        property bool canSolo: true
        property var words: null
        readonly property var fx: root.effect(type)
        readonly property bool isOn: root.on(type)
        readonly property bool soloed: root.solo !== "" && fx !== null && root.solo === fx.id
        width: parent ? parent.width : 0; height: Theme.px(lined ? 62 : 44)
        readonly property bool lined: width < Theme.px(340)      // (no room beside each other: the slider goes under the name)
        Rectangle { width: parent.width; height: 1; color: Theme.line }
        SluiceSwitch {
            visible: part.hasSwitch && !part.locked
            anchors.verticalCenter: parent.verticalCenter
            checked: part.isOn
            onToggled: root.setOn(part.type, checked)
            Accessible.name: part.label
        }
        Words { visible: part.locked; x: part.lined ? name.x + name.implicitWidth + 8 : 48; y: part.lined ? name.y + 2 : name.y + name.height - 1; text: "always on"; size: 10.5; color: Theme.dim }
        Words {
            id: name
            x: 48; y: part.lined ? 9 : (part.height - height) / 2 - (part.locked ? 6 : 0)
            width: part.lined ? part.width - 90 : Theme.px(124); elide: Text.ElideRight
            text: part.label
            color: part.isOn || part.locked ? Theme.text : Theme.faint
        }
        Rectangle { visible: root.changed([part.type]) && part.hasSwitch; x: 40; anchors.verticalCenter: parent.verticalCenter; width: 5; height: 5; radius: 3; color: Theme.stream }
        ValueSlider {
            x: part.lined ? 48 : name.x + name.width + 10; width: part.width - x - 34; y: part.lined ? name.y + name.height + 2 : (part.height - height) / 2
            readonly property var spec: root.specs[part.type + "." + part.key] || [0, 1, 0]
            from: spec[0]; to: spec[1]; stepSize: part.step; decimals: part.decimals; unit: part.unit; centred: part.centred; words: part.words
            value: root.value(part.type, part.key)
            dimmed: !part.isOn && !part.locked
            mixer: root.mixer
            name: part.label
            onMoved: function(v) { root.setValue(part.type, part.key, v) }
        }
        HudButton {   // the ear: hear only this part
            visible: part.canSolo && part.fx !== null
            anchors.right: parent.right; anchors.rightMargin: -6; anchors.verticalCenter: parent.verticalCenter
            width: 30; height: 28; flat: !part.soloed; icon: "ear"; tone: part.soloed ? Theme.yellow : Theme.text; checked: part.soloed
            onClicked: root.soloRequested(part.soloed ? "" : part.fx.id)
            Accessible.name: (part.soloed ? "Stop hearing only " : "Hear only ") + part.label
        }
    }

    // the head
    Item {
        id: head
        x: 24; y: 12; width: parent.width - 44; height: 34
        HudButton { id: back; anchors.verticalCenter: parent.verticalCenter; icon: "arrow-left"; text: root.width < 480 ? "" : "Mixer"; onClicked: root.closed(); Accessible.name: "Back to the mixer" }
        Words {
            x: back.width + 12; anchors.verticalCenter: parent.verticalCenter
            width: Math.max(40, tools.x - x - 8); elide: Text.ElideRight
            // (0.16.0-beta.2: a channel's own name when it is not the mic's)
            text: root.forMic ? "Fine-tune my voice" : "Effects on " + (root.channel ? root.channel.label : ""); size: 18; weight: 2
        }
        Row {
            id: tools
            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
            HudButton {
                // (0.16.0-beta.2) everything back where the voice started, your own styles included
                visible: root.forMic && !!root.voice.base_style && (root.voice.changed || []).length > 0 && root.width > 560
                text: "Back to " + (root.voice.base_style || "the style")
                onClicked: root.edit("restore_base", [root.channel.id])
            }
            HudButton {
                icon: "ear"; text: root.width < 420 ? "" : root.comparing ? "Hearing it off…" : "Hold to compare"
                checked: root.comparing
                function compare(on) {
                    if (!root.channel || root.comparing === on) return
                    root.comparing = on
                    // (0.16.0-beta.2) letting go goes back to what was on before, hearing one part only included
                    root.mixer.set_preview(root.channel.id, on ? "original" : root.solo !== "" ? "solo:" + root.solo : "")
                }
                MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onPressed: parent.compare(true); onReleased: parent.compare(false); onCanceled: parent.compare(false) }
                Keys.onPressed: function(e) { if (e.key === Qt.Key_Space && !e.isAutoRepeat) { compare(true); e.accepted = true } }
                Keys.onReleased: function(e) { if (e.key === Qt.Key_Space && !e.isAutoRepeat) { compare(false); e.accepted = true } }
                Component.onDestruction: compare(false)
                Accessible.name: "Hold to hear it without these settings"
            }
        }
    }
    Flickable {
        id: scroller
        x: 24; y: 56; width: root.width - 32; height: root.height - y
        contentHeight: Math.max(left.height, two ? right.height : left.height + 14 + right.height) + 16
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: scroller.contentHeight > scroller.height + 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff; width: 7 }
        readonly property bool two: width >= 780
        readonly property real cw: two ? (width - 12 - 14) / 2 : width - 12
        Column {
            id: left
            width: scroller.cw; spacing: 14
            Group {
                title: "Background noise"; types: ["noise_gate", "noise_reducer", "echo_reducer"]
                Part { type: "noise_gate"; key: "threshold_db"; label: "Gate opens above" }
                Part { type: "noise_reducer"; key: "reduction_db"; label: "Noise removal" }
                Part { type: "echo_reducer"; key: "reduction_db"; label: "Room echo" }
            }
            Group {
                title: "Steady level"; types: ["compressor", "limiter", "gain"]
                Part { type: "compressor"; key: "ratio"; label: "Even out"; step: 0.5; words: function(v) { return (Math.round(v * 10) / 10) + " : 1" } }
                Part { type: "compressor"; key: "threshold_db"; label: "Starts at"; hasSwitch: false; canSolo: false }
                Part { type: "limiter"; key: "threshold_db"; label: "Never louder than"; step: 0.5; decimals: 1; locked: true }
                Part { type: "gain"; key: "gain_db"; label: "Input level"; step: 0.5; decimals: 1; centred: true }
            }
        }
        Column {
            id: right
            x: scroller.two ? scroller.cw + 14 : 0; y: scroller.two ? 0 : left.height + 14
            width: scroller.cw; spacing: 14
            Group {
                title: "Tone"; types: ["eq", "highpass", "deesser"]; hasSwitch: true
                Item {   // the tone curve: three points, low, middle and high, dragged up or down
                    id: curve
                    width: parent.width; height: 92 + Theme.px(28)
                    readonly property var bands: [["low_db", 0.16, "Low"], ["mid_db", 0.5, "Middle"], ["high_db", 0.84, "High"]]
                    readonly property bool isOn: root.on("eq")
                    SluiceSwitch { anchors.right: parent.right; y: -32; checked: curve.isOn; onToggled: root.setOn("eq", checked); Accessible.name: "Tone curve" }
                    Rectangle {
                        id: graph
                        width: parent.width; height: 92
                        color: Theme.well; radius: 8
                        opacity: curve.isOn ? 1 : 0.45
                        function yOf(db) { return height / 2 - db / 15 * (height / 2 - 10) }
                        Canvas {
                            anchors.fill: parent
                            property var vals: [root.value("eq", "low_db"), root.value("eq", "mid_db"), root.value("eq", "high_db")]
                            onValsChanged: requestPaint()
                            onWidthChanged: requestPaint()
                            onPaint: {
                                var g = getContext("2d"); g.reset()
                                g.strokeStyle = "rgba(255,255,255,0.12)"; g.setLineDash([3, 5]); g.beginPath(); g.moveTo(0, height / 2); g.lineTo(width, height / 2); g.stroke(); g.setLineDash([])
                                var xs = [0, curve.bands[0][1], curve.bands[1][1], curve.bands[2][1], 1].map(function(x) { return x * width })
                                var ys = [vals[0], vals[0], vals[1], vals[2], vals[2]].map(function(d) { return graph.yOf(d) })
                                g.strokeStyle = Theme.text; g.lineWidth = 2; g.beginPath(); g.moveTo(xs[0], ys[0])
                                for (var i = 1; i < xs.length; i++) { var m = (xs[i - 1] + xs[i]) / 2; g.bezierCurveTo(m, ys[i - 1], m, ys[i], xs[i], ys[i]) }
                                g.stroke()
                            }
                        }
                        Repeater {
                            model: curve.bands
                            Rectangle {
                                id: point
                                required property var modelData
                                readonly property real db: root.value("eq", modelData[0])
                                property real held: NaN
                                x: graph.width * modelData[1] - 7; y: graph.yOf(isNaN(held) ? db : held) - 7
                                width: 14; height: 14; radius: 7
                                color: Theme.bg; border.color: activeFocus ? Theme.yellow : Theme.text; border.width: 2
                                activeFocusOnTab: true
                                function to(v) { root.setValue("eq", modelData[0], Math.max(-15, Math.min(15, Math.round(v * 2) / 2))) }
                                Keys.onUpPressed: to(db + 0.5)
                                Keys.onDownPressed: to(db - 0.5)
                                MouseArea {
                                    anchors.fill: parent; anchors.margins: -8
                                    preventStealing: true
                                    cursorShape: Qt.SizeVerCursor
                                    property real startY: 0
                                    property real startDb: 0
                                    onPressed: function(e) { point.forceActiveFocus(); startY = mapToItem(graph, e.x, e.y).y; startDb = point.db; root.mixer.hold(true) }
                                    onPositionChanged: function(e) {
                                        if (!pressed) return
                                        var v = Math.max(-15, Math.min(15, Math.round((startDb - (mapToItem(graph, e.x, e.y).y - startY) / ((graph.height / 2 - 10) / 15)) * 2) / 2))
                                        point.held = v
                                        point.to(v)
                                    }
                                    onReleased: { point.held = NaN; root.mixer.hold(false) }
                                    onCanceled: { point.held = NaN; root.mixer.hold(false) }
                                    onDoubleClicked: { point.held = NaN; root.mixer.hold(false); point.to(0) }
                                }
                                Accessible.role: Accessible.Slider
                                Accessible.name: modelData[2] + " tones"
                                Accessible.description: root.signed(db)
                            }
                        }
                    }
                    Repeater {
                        model: curve.bands
                        Words {
                            required property var modelData
                            width: 130; x: Math.max(0, Math.min(curve.width - width, graph.width * modelData[1] - width / 2)); y: 97
                            horizontalAlignment: Text.AlignHCenter; size: 12; color: Theme.dim
                            text: modelData[2] + " " + root.signed(root.value("eq", modelData[0]))
                        }
                    }
                }
                Part { type: "highpass"; key: "cutoff_frequency_hz"; label: "Cut low rumble"; unit: "Hz"; step: 5 }
                Part { type: "deesser"; key: "reduction_db"; label: "Soften S sounds"; step: 0.5; decimals: 1 }
            }
            Group {
                title: "My own styles"
                visible: root.forMic
                Repeater {
                    model: root.mine
                    Item {
                        id: mineRow
                        required property string modelData
                        property bool sure: false
                        Timer { running: mineRow.sure; interval: 5000; onTriggered: mineRow.sure = false }
                        width: parent.width; height: Theme.px(44)
                        Rectangle { width: parent.width; height: 1; color: Theme.line }
                        Words { anchors.verticalCenter: parent.verticalCenter; width: parent.width - buttons.width - 10; elide: Text.ElideRight; text: mineRow.modelData }
                        Row {
                            id: buttons
                            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                            HudButton { height: 28; text: root.voice.style === mineRow.modelData ? "In use" : "Use"; enabled: root.voice.style !== mineRow.modelData; onClicked: root.mixer.apply_preset(root.channel.id, "mine", mineRow.modelData); Accessible.name: "Use " + mineRow.modelData }
                            HudButton {
                                height: 28; text: mineRow.sure ? "Delete it?" : "Delete"; tone: Theme.stream
                                onClicked: {
                                    if (!mineRow.sure) { mineRow.sure = true; return }
                                    var name = mineRow.modelData
                                    root.mixer.delete_preset(name)
                                    savedNote.text = "Deleted “" + name + "”."
                                    root.again++
                                }
                                Accessible.name: (mineRow.sure ? "Really delete " : "Delete ") + mineRow.modelData
                            }
                        }
                    }
                }
                Item {
                    width: parent.width; height: Theme.px(50)
                    Rectangle { width: parent.width; height: 1; color: Theme.line }
                    TextBox { id: presetName; anchors.verticalCenter: parent.verticalCenter; width: parent.width - saveButton.width - 10; hint: "Name this style"; onAccepted: saveButton.activate(); onTextChanged: saveButton.replaceAsk = false }
                    HudButton {
                        id: saveButton
                        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                        // (0.16.0-beta.2) a name already used asks first: it was replaced without a word
                        property bool replaceAsk: false
                        text: replaceAsk ? "Replace it?" : "Save"
                        tone: replaceAsk ? Theme.stream : Theme.text
                        enabled: presetName.text.trim() !== ""
                        onClicked: {
                            if (root.mine.indexOf(presetName.text.trim()) >= 0 && !replaceAsk) { replaceAsk = true; return }
                            replaceAsk = false
                            savedNote.text = root.mixer.save_preset(root.channel.id, presetName.text); presetName.text = ""; root.again++
                        }
                    }
                }
                Words { id: savedNote; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; bottomPadding: 8; size: 12; color: Theme.dim }
            }
        }
    }
}
