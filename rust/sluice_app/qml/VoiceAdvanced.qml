// SPDX-License-Identifier: GPL-3.0-or-later
// Voice › Advanced (0.16.0-beta.1): every setting behind the three dials, beside the mic card. Each part has a switch and
// its values a slider (double-click a value to type it); choices are lists. An orange dot marks what moved since the
// style or room was chosen, and each section has Reset. S hears only that part (Solo; the status bar says so while it is
// on). The safety limit can be moved but not switched off. Save as my own preset keeps all of it under a name.
import QtQuick
import QtQuick.Controls
import Sluice

Rectangle {
    id: root
    property var channel: null
    property bool forMic: true               // (0.16.0-beta.2) the mic's channel (else a channel's "Its effects…")
    property var mixer: null
    property var voice: ({})
    property var settings: ({})
    property string solo: ""                 // the effect heard alone, or ""
    signal closed()
    signal soloRequested(string effectId)
    signal savedPreset()
    onSavedPreset: mineList.again++
    color: Theme.sheet
    border.color: Theme.edge
    radius: 2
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
    function edit(op, args) { if (mixer) return mixer.edit(op, JSON.stringify(args)); return "" }
    function ensure(type) { var e = effect(type); return e ? e.id : edit("add_effect", [channel.id, type]) }
    function setOn(type, wanted) {
        if (!channel || !mixer) return
        var e = effect(type)
        if (!e) { if (wanted) edit("add_effect", [channel.id, type]) }
        else mixer.set_effect_bypass(channel.id, e.id, !wanted)
    }
    function setValue(type, key, v) { if (!channel) return; var id = ensure(type); if (id) edit("set_effect_param", [channel.id, id, key, v]) }
    function changed(types) { var c = voice.changed || []; return types.some(function(t) { return c.indexOf(t) >= 0 }) }

    // a part: its switch, its name, a slider or a list, S and the change mark
    component Part: Item {
        id: part
        required property var panel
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
        property var choices: null           // [[value, words], …] instead of a slider
        readonly property var fx: part.panel.effect(type)
        readonly property bool isOn: part.panel.on(type)
        width: parent ? parent.width : 0; height: 36
        SluiceSwitch {
            visible: part.hasSwitch && !part.locked
            x: 0; anchors.verticalCenter: parent.verticalCenter
            checked: part.locked || part.isOn
            enabled: !part.locked
            onToggled: part.panel.setOn(part.type, checked)
            Accessible.name: part.label
        }
        Text {
            x: 46; anchors.verticalCenter: parent.verticalCenter
            width: 150; elide: Text.ElideRight
            textFormat: Text.PlainText
            // (0.16.0-beta.2: "always on" is said where the switch would be; it cut the label to "Never louder than · alwa…")
            text: part.label
            color: Theme.you; opacity: part.isOn || !part.hasSwitch || part.locked ? 1 : 0.45
            font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
        }
        Text {
            visible: part.locked
            x: 0; width: 40; anchors.verticalCenter: parent.verticalCenter
            text: "ALWAYS\nON"; lineHeight: 0.9; horizontalAlignment: Text.AlignHCenter
            color: Theme.dim; font.family: Theme.monoFamily; font.pixelSize: Theme.px(8)
            Accessible.name: part.label + " is always on"
        }
        ValueSlider {
            visible: !part.choices
            x: 200; width: part.width - 200 - 58; anchors.verticalCenter: parent.verticalCenter
            readonly property var spec: part.panel.specs[part.type + "." + part.key] || [0, 1, 0]
            from: spec[0]; to: spec[1]; stepSize: part.step; decimals: part.decimals; unit: part.unit; centred: part.centred
            value: part.panel.value(part.type, part.key)
            dimmed: part.hasSwitch && !part.isOn && !part.locked
            mixer: part.panel.mixer
            name: part.label
            onMoved: function(v) { part.panel.setValue(part.type, part.key, v) }
        }
        SluiceCombo {
            visible: !!part.choices
            x: 200; width: 130; height: 24; anchors.verticalCenter: parent.verticalCenter
            model: part.choices || []
            textRole: "1"
            selected: { var v = part.panel.value(part.type, part.key), c = part.choices || []; var best = -1, d = 1e9; for (var i = 0; i < c.length; i++) if (Math.abs(c[i][0] - v) < d) { d = Math.abs(c[i][0] - v); best = i } return best }
            onActivated: function(i) { part.panel.setValue(part.type, part.key, part.choices[i][0]) }
            opacity: part.hasSwitch && !part.isOn ? 0.45 : 1
            Accessible.name: part.label
        }
        Rectangle {   // S: hear only this part
            visible: part.canSolo && part.fx !== null
            x: part.width - 46; anchors.verticalCenter: parent.verticalCenter
            width: 22; height: 20; radius: 2
            color: part.panel.solo !== "" && part.fx && part.panel.solo === part.fx.id ? Theme.yellow : Theme.fill
            Text { anchors.centerIn: parent; text: "S"; color: part.panel.solo !== "" && part.fx && part.panel.solo === part.fx.id ? Theme.bg : Theme.text2; font.family: Theme.monoFamily; font.pixelSize: Theme.px(9) }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: part.panel.soloRequested(part.panel.solo === part.fx.id ? "" : part.fx.id) }
            Accessible.role: Accessible.Button
            Accessible.name: "Hear only " + part.label
        }
        Rectangle {
            visible: part.panel.changed([part.type])
            x: part.width - 16; anchors.verticalCenter: parent.verticalCenter
            width: 6; height: 6; radius: 3; color: Theme.stream
        }
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
    }
    component Section: Item {
        id: sec
        required property var panel
        property string text: ""
        property bool reset: true            // (0.16.0-beta.2) Reset puts these parts back where the voice started
        property var types: []
        width: parent ? parent.width : 0; height: 30
        Text { y: 12; text: sec.text; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(10); font.letterSpacing: 2.4 }
        Text {
            visible: sec.reset && sec.types.length > 0 && sec.panel.changed(sec.types)
            anchors.right: parent.right; y: 11
            text: "Reset"; color: Theme.stream; font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
            MouseArea { anchors.fill: parent; anchors.margins: -4; cursorShape: Qt.PointingHandCursor; onClicked: sec.panel.mixer.edit("restore_base", JSON.stringify([sec.panel.channel.id, sec.types])) }
            Accessible.role: Accessible.Button
            Accessible.name: "Reset " + sec.text.toLowerCase()
        }
    }

    // the head
    // (0.16.0-beta.2: a channel's own name when it is not the mic's: "Its effects…" opened "Voice · Advanced" for Music)
    Text { x: 24; y: 20; text: (root.forMic ? "VOICE" : (root.channel ? root.channel.name.toUpperCase() : "")) + " · ADVANCED"; color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); font.letterSpacing: 3.2 }
    HudButton {
        anchors.right: closeX.left; anchors.rightMargin: 12; y: 14
        height: 24
        // (0.16.0-beta.2) everything back where the voice started, your own presets included (it did nothing for those)
        visible: !!root.voice.base_style && (root.voice.changed || []).length > 0
        text: "Back to " + (root.voice.base_style || "the preset")
        onClicked: root.mixer.edit("restore_base", JSON.stringify([root.channel.id]))
    }
    Text {
        id: closeX
        anchors.right: parent.right; anchors.rightMargin: 20; y: 16
        text: "✕"; color: closeMouse.containsMouse ? Theme.you : Theme.dim
        font.family: Theme.textFamily; font.pixelSize: Theme.px(15)
        MouseArea { id: closeMouse; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.closed() }
        Accessible.role: Accessible.Button
        Accessible.name: "Close Advanced"
    }
    Text {
        id: intro
        x: 24; y: 46; width: root.width - 48
        wrapMode: Text.WordWrap
        textFormat: Text.StyledText
        text: "Switch any part off, change any value, double-click a number to type it. <font color='" + Theme.stream + "'>●</font> moved since " + (root.voice.base_style ? root.voice.base_style + " was chosen" : "the style was chosen") + ". S hears only that part."
        color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
    }
    Rectangle { x: 0; y: intro.y + intro.height + 12; width: root.width; height: 1; color: Theme.line }
    Flickable {
        id: scroller
        x: 24; y: intro.y + intro.height + 14
        width: root.width - 40; height: root.height - y - 8
        contentHeight: list.implicitHeight + 16
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
        Column {
            id: list
            width: scroller.width - 16
            Section { panel: root; text: "BACKGROUND NOISE"; types: ["noise_gate", "noise_reducer", "echo_reducer"] }
            Part { panel: root; type: "noise_gate"; key: "threshold_db"; label: "Gate opens above" }
            Part { panel: root; type: "noise_reducer"; key: "reduction_db"; label: "Noise removal" }
            Part { panel: root; type: "echo_reducer"; key: "reduction_db"; label: "Room echo" }
            Section { panel: root; text: "TONE"; types: ["eq", "highpass", "deesser"] }
            Item {   // the tone curve: three points, low, middle and high, dragged up or down
                id: curve
                width: list.width; height: 132
                readonly property var bands: [["low_db", 0.16, "Low"], ["mid_db", 0.55, "Middle"], ["high_db", 0.84, "High"]]
                readonly property bool isOn: root.on("eq")
                SluiceSwitch { y: 6; checked: curve.isOn; onToggled: root.setOn("eq", checked); Accessible.name: "Tone curve" }
                Text { x: 46; y: 8; text: "Tone curve"; color: Theme.you; opacity: curve.isOn ? 1 : 0.45; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
                Rectangle { visible: root.changed(["eq"]); x: list.width - 16; y: 13; width: 6; height: 6; radius: 3; color: Theme.stream }
                Rectangle {
                    id: graph
                    x: 0; y: 34; width: parent.width - 24; height: 76
                    color: "#06d4eef6"; radius: 2
                    opacity: curve.isOn ? 1 : 0.45
                    function yOf(db) { return height / 2 - db / 15 * (height / 2 - 8) }
                    Canvas {
                        id: curveCanvas
                        anchors.fill: parent
                        property var vals: [root.value("eq", "low_db"), root.value("eq", "mid_db"), root.value("eq", "high_db")]
                        onValsChanged: requestPaint()
                        onPaint: {
                            var g = getContext("2d"); g.reset()
                            g.strokeStyle = Theme.dim; g.setLineDash([2, 4]); g.beginPath(); g.moveTo(0, height / 2); g.lineTo(width, height / 2); g.stroke(); g.setLineDash([])
                            var xs = [0, curve.bands[0][1], curve.bands[1][1], curve.bands[2][1], 1]
                            var ys = [vals[0], vals[0], vals[1], vals[2], vals[2]]
                            g.strokeStyle = Theme.you; g.lineWidth = 2; g.beginPath()
                            for (var i = 0; i < xs.length; i++) { var x = xs[i] * width, y = graph.yOf(ys[i]); if (i === 0) g.moveTo(x, y); else g.lineTo(x, y) }
                            g.stroke()
                        }
                    }
                    Repeater {
                        model: curve.bands
                        Rectangle {
                            required property var modelData
                            readonly property real db: root.value("eq", modelData[0])
                            x: graph.width * modelData[1] - 7; y: graph.yOf(isNaN(held) ? db : held) - 7
                            width: 14; height: 14; radius: 7
                            color: Theme.bg; border.color: Theme.you; border.width: 2
                            property real held: NaN
                            MouseArea {
                                anchors.fill: parent; anchors.margins: -6
                                preventStealing: true
                                cursorShape: Qt.SizeVerCursor
                                property real startY: 0
                                property real startDb: 0
                                onPressed: function(e) { startY = e.y; startDb = parent.db; if (root.mixer) root.mixer.hold(true) }
                                onPositionChanged: function(e) {
                                    if (!pressed) return
                                    var v = Math.max(-15, Math.min(15, Math.round((startDb - (e.y - startY) / ((graph.height / 2 - 8) / 15)) * 2) / 2))
                                    parent.held = v
                                    root.setValue("eq", parent.modelData[0], v)
                                }
                                onReleased: { parent.held = NaN; if (root.mixer) root.mixer.hold(false) }
                                onCanceled: { parent.held = NaN; if (root.mixer) root.mixer.hold(false) }
                            }
                            Accessible.role: Accessible.Slider
                            Accessible.name: modelData[2] + " band"
                        }
                    }
                }
                Repeater {
                    model: curve.bands
                    Text {
                        required property var modelData
                        x: graph.width * modelData[1] - 40; y: graph.y + graph.height + 4; width: 80
                        horizontalAlignment: Text.AlignHCenter
                        textFormat: Text.StyledText
                        text: modelData[2] + " <font color='" + Theme.you + "'>" + (root.value("eq", modelData[0]) > 0 ? "+" : "") + root.value("eq", modelData[0]).toFixed(1).replace("-", "−") + " dB</font>"
                        color: Theme.dim; font.family: Theme.monoFamily; font.pixelSize: Theme.px(10)
                    }
                }
            }
            Part { panel: root; type: "highpass"; key: "cutoff_frequency_hz"; label: "Cut low rumble"; unit: "Hz"; step: 5 }
            Part { panel: root; type: "deesser"; key: "reduction_db"; label: "Soften S sounds"; step: 0.5; decimals: 1 }
            Section { panel: root; text: "STEADY LEVEL"; types: ["compressor", "limiter"] }
            Part { panel: root; type: "compressor"; key: "ratio"; label: "Even out"; choices: [[1.5, "1.5 : 1 gentle"], [2, "2 : 1"], [2.5, "2.5 : 1"], [3, "3 : 1"], [3.5, "3.5 : 1"], [4, "4 : 1"], [6, "6 : 1"], [8, "8 : 1 firm"]] }
            Part { panel: root; type: "compressor"; key: "threshold_db"; label: "Starts at"; hasSwitch: false; canSolo: false }
            Part { panel: root; type: "limiter"; key: "threshold_db"; label: "Never louder than"; step: 0.5; decimals: 1; locked: true }
            Section { panel: root; text: "MIC"; types: ["gain"] }
            Part { panel: root; type: "gain"; key: "gain_db"; label: "Input level"; step: 0.5; decimals: 1; centred: true }
            Item {
                width: list.width; height: 36
                Text { x: 46; anchors.verticalCenter: parent.verticalCenter; text: "Tell me if I talk while muted"; color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
                SluiceSwitch {
                    anchors.verticalCenter: parent.verticalCenter
                    checked: root.settings.warn_talking_muted !== false
                    onToggled: root.mixer.choose_setting("warn_talking_muted", JSON.stringify(checked))
                    Accessible.name: "Tell me if I talk while muted"
                }
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
            }
            Section { panel: root; text: "YOUR OWN" }
            Item {
                width: list.width; height: 44
                Row {
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 10
                    Rectangle {
                        width: 170; height: 26; radius: 2; color: Theme.fill
                        TextInput {
                            id: presetName
                            anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                            verticalAlignment: TextInput.AlignVCenter; clip: true
                            color: Theme.you; selectionColor: Theme.stream
                            font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                            onAccepted: saveButton.activate()
                            onTextChanged: saveButton.replaceAsk = false
                            Accessible.name: "Name for your preset"
                            Text { visible: !parent.text && !parent.activeFocus; anchors.verticalCenter: parent.verticalCenter; text: "A name for it"; color: Theme.faint; font: parent.font }
                        }
                    }
                    HudButton {
                        id: saveButton
                        height: 26
                        // (0.16.0-beta.2) a name already used asks first: it was replaced without a word
                        readonly property bool taken: {
                            var n = presetName.text.trim()
                            if (!n || !root.mixer || !root.channel) return false
                            var mine = (JSON.parse(root.mixer.presets(root.channel.id) || "{}").mine) || []
                            return mine.indexOf(n) >= 0
                        }
                        property bool replaceAsk: false
                        text: replaceAsk ? "Replace “" + presetName.text.trim() + "”?" : "Save as my own preset"
                        tone: replaceAsk ? Theme.stream : Theme.text
                        enabled: presetName.text.trim() !== ""
                        onClicked: {
                            if (taken && !replaceAsk) { replaceAsk = true; return }
                            replaceAsk = false
                            savedNote.text = root.mixer.save_preset(root.channel.id, presetName.text); presetName.text = ""; root.savedPreset()
                        }
                    }
                }
            }
            // (0.16.0-beta.8) your own presets, each with Delete: they could be made and replaced, but never taken off
            Repeater {
                id: mineList
                property int again: 0
                model: { again; return root.mixer && root.channel ? (JSON.parse(root.mixer.presets(root.channel.id) || "{}").mine || []) : [] }
                Item {
                    id: mineRow
                    required property string modelData
                    property bool sure: false
                    width: list.width; height: 34
                    Text {
                        anchors.verticalCenter: parent.verticalCenter; x: 10; width: parent.width - 150
                        elide: Text.ElideRight; textFormat: Text.PlainText
                        text: mineRow.modelData; color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                    }
                    HudButton {
                        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                        height: 24; fontSize: 11
                        text: mineRow.sure ? "Delete it?" : "Delete"
                        tone: mineRow.sure ? Theme.red : Theme.text
                        onClicked: {
                            if (!mineRow.sure) { mineRow.sure = true; return }
                            var name = mineRow.modelData
                            root.mixer.delete_preset(name)
                            savedNote.text = "Deleted “" + name + "”."
                            root.savedPreset()
                        }
                        Accessible.name: (mineRow.sure ? "Really delete " : "Delete ") + mineRow.modelData
                    }
                }
            }
            Text { id: savedNote; visible: text !== ""; width: list.width; wrapMode: Text.WordWrap; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
        }
    }
}
