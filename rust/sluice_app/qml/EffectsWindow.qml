// SPDX-License-Identifier: GPL-3.0-or-later
// A channel's effects (ui_effects in the Python window): each built-in effect with its switch and settings, in the order
// they run; add one, remove one, move it, or put in the recommended voice chain. Every change is heard at once.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Window
import Sluice

ApplicationWindow {
    id: root
    // Qt's own controls (lists, switches, sliders, menus) in Sluice's dark colours, in both looks
    palette.window: Theme.clean ? "#1c1e24" : "#0b0e13"
    palette.windowText: Theme.text
    palette.base: Theme.clean ? "#2a2d35" : "#111720"
    palette.alternateBase: Theme.clean ? "#30333b" : "#151c26"
    palette.text: Theme.text
    palette.button: Theme.clean ? "#30333b" : "#151c26"
    palette.buttonText: Theme.text
    palette.highlight: Theme.listen
    palette.highlightedText: "#ffffff"
    palette.mid: Theme.edgeHi
    palette.dark: Theme.edge
    palette.light: Theme.clean ? "#3a3d46" : "#1d2530"
    palette.placeholderText: Theme.dim
    property var mixer: null
    property var channel: null      // the channel's settings (kept up to date by the window)
    property var activity: ({})     // per effect: dB it takes off now
    title: channel ? "Effects: " + channel.label + " · Sluice" : "Effects · Sluice"
    width: 720; height: 640
    minimumWidth: 520; minimumHeight: 400
    color: Theme.clean ? "#1c1e24" : "#0b0e13"

    // effects.BUILTINS: each setting's key, name, range, default and unit
    readonly property var specs: ({
        gain: [["gain_db", "Gain", -24, 24, 0, "dB"]],
        highpass: [["cutoff_frequency_hz", "Cutoff", 20, 500, 100, "Hz"]],
        echo_reducer: [["reverb_time", "Room echo time", 0.2, 2, 0.6, "s"], ["reduction_db", "Reduction", 0, 20, 9, "dB"]],
        noise_reducer: [["reduction_db", "Reduction", 0, 24, 12, "dB"], ["ai", "Kind", 0, 1, 0, "choice", ["Standard", "AI"]]],
        noise_gate: [["threshold_db", "Threshold", -80, 0, -40, "dB"], ["depth_db", "Depth", 0, 60, 24, "dB"],
                     ["attack_ms", "Attack", 0.5, 50, 2, "ms"], ["hold_ms", "Hold", 0, 500, 120, "ms"],
                     ["release_ms", "Release", 10, 1000, 150, "ms"]],
        eq: [["low_hz", "Low freq", 40, 500, 120, "Hz"], ["low_db", "Low gain", -15, 15, -2, "dB"],
             ["mid_hz", "Mid freq", 200, 5000, 250, "Hz"], ["mid_db", "Mid gain", -15, 15, -4, "dB"],
             ["mid_q", "Mid Q", 0.3, 5, 1, ""], ["high_hz", "High freq", 2000, 12000, 10000, "Hz"],
             ["high_db", "High gain", -15, 15, 1, "dB"]],
        deesser: [["reduction_db", "Amount", 0, 12, 6, "dB"]],
        compressor: [["threshold_db", "Threshold", -60, 0, -18, "dB"], ["ratio", "Ratio", 1, 20, 3, ":1"],
                     ["attack_ms", "Attack", 1, 100, 10, "ms"], ["release_ms", "Release", 10, 1000, 100, "ms"],
                     ["makeup_db", "Makeup gain", 0, 24, 2, "dB"]],
        limiter: [["threshold_db", "Ceiling", -20, 0, -2, "dB"], ["release_ms", "Release", 10, 500, 60, "ms"]]
    })
    readonly property var hints: ({
        gain: "Turns the channel up or down before everything else.",
        highpass: "Removes rumble below the Cutoff: desk knocks, traffic, an air conditioner's hum.",
        echo_reducer: "Made for a microphone. Lowers the tail of your room's echo while you talk.",
        noise_reducer: "Made for a microphone. Standard lowers steady noise; AI also follows noise that changes (48 kHz).",
        noise_gate: "Turns the room down between your words.",
        eq: "Low, mid and high: take some boom out, add a little air.",
        deesser: "Tames harsh “s” and “sh” sounds.",
        compressor: "Evens out your volume: what goes over the Threshold is turned down by the Ratio.",
        limiter: "Nothing gets past the Ceiling."
    })
    readonly property var kinds: [["gain", "Gain"], ["highpass", "High-pass"], ["echo_reducer", "Echo Reducer"],
        ["noise_reducer", "Noise Reducer"], ["noise_gate", "Noise Gate"], ["eq", "3-Band EQ"], ["deesser", "De-esser"],
        ["compressor", "Compressor"], ["limiter", "Limiter"]]
    // the effects' ids: the list is made again only when one is added, removed or moved (0.15.0-beta.20: it was made again
    // on every change, so a slider being dragged was destroyed after its first step)
    property var effectIds: []
    onChannelChanged: {
        var ids = channel ? (channel.effects || []).map(function(e) { return e.id }) : []
        if (ids.length !== effectIds.length || ids.some(function(x, i) { return x !== effectIds[i] })) effectIds = ids
    }
    function effectById(id) { return (channel ? (channel.effects || []) : []).find(function(e) { return e.id === id }) || ({ params: {} }) }
    function edit(op, args) { if (mixer) return mixer.edit(op, JSON.stringify(args)); return "" }
    function value(e, spec) { return e.params && e.params[spec[0]] !== undefined ? e.params[spec[0]] : spec[4] }
    // the choices for this channel (presets.rs), looked at again whenever the channel changes or one is chosen
    property int psTick: 0
    readonly property var ps: { psTick; return root.channel && root.mixer ? JSON.parse(root.mixer.presets(root.channel.id) || "{}") : ({}) }
    // (hearing the original or comparing stops when the window closes: it is never saved)
    onVisibleChanged: if (!visible && root.channel && root.mixer && ps.preview) { root.mixer.set_preview(root.channel.id, ""); psTick++ }
    function shown(v, spec) {
        if (spec[5] === "choice") return spec[6][Math.round(v)]
        var digits = Math.abs(spec[3] - spec[2]) <= 5 ? 2 : Math.abs(spec[3] - spec[2]) <= 50 ? 1 : 0
        return v.toFixed(digits).replace("-", "−") + (spec[5] ? " " + spec[5] : "")
    }

    property alias picture: picture
    function measure(kind, channel) { measureDialog.begin(kind, channel) }
    Rectangle {   // (the window's own picture, for snapshots)
    id: picture
    anchors.fill: parent
    color: root.color
    ColumnLayout {
        id: layout
        anchors.fill: parent
        anchors.margins: 18
        spacing: 12
        RowLayout {
            Layout.fillWidth: true
            Text { text: root.channel ? Theme.cased(root.channel.label + " effects") : ""; color: Theme.text; font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily; font.pixelSize: Theme.px(18); font.weight: Font.DemiBold; Layout.fillWidth: true }
            HudButton {
                text: "Voice chain"
                onClicked: if (root.channel) root.edit("apply_voice_chain", [root.channel.id])
                Accessible.description: "Put in the recommended chain for a voice"
            }
            HudButton { text: "Add ▾"; tone: Theme.listen; onClicked: addMenu.popup() }
            Menu {
                id: addMenu
                Repeater {
                    model: root.kinds
                    MenuItem {
                        required property var modelData
                        text: modelData[1]
                        onTriggered: if (root.channel) root.edit("add_effect", [root.channel.id, modelData[0]])
                    }
                }
            }
        }
        // Room, Voice style and your presets (0.15.0-beta.21, as the Python window had: presets.rs has the values). The
        // button that matches the effects now is lit; once a value is moved, none is ("changed"), and a choice puts them back.
        Repeater {
            model: root.channel && (root.channel.effects || []).length > 0 ? [["room", "Room", "rooms"], ["style", "Voice style", "styles"]] : []
            RowLayout {
                id: choiceRow
                required property var modelData
                Layout.fillWidth: true
                spacing: 6
                Text { text: Theme.cased(modelData[1]); color: Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(11); Layout.preferredWidth: 84 }
                Flow {
                    Layout.fillWidth: true
                    spacing: 6
                    Repeater {
                        model: root.ps[choiceRow.modelData[2]] || []
                        HudButton {
                            required property var modelData
                            height: 28
                            text: modelData[0]
                            checked: root.ps[choiceRow.modelData[0]] === modelData[0]
                            tone: Theme.listen
                            onClicked: { root.mixer.apply_preset(root.channel.id, choiceRow.modelData[0], modelData[0]); root.psTick++ }
                            Accessible.description: modelData[1]
                        }
                    }
                    Text {
                        visible: root.ps[choiceRow.modelData[0]] === ""
                        height: 28; verticalAlignment: Text.AlignVCenter
                        text: "(changed)"; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                    }
                }
            }
        }
        Flow {
            visible: root.channel !== null && (root.channel.effects || []).length > 0
            Layout.fillWidth: true
            spacing: 8
            SluiceCombo {
                id: mine
                width: 190
                model: ["My presets…"].concat(root.ps.mine || [])
                onActivated: function(i) {
                    if (i > 0) { root.mixer.apply_preset(root.channel.id, "mine", model[i]); root.psTick++ }
                    currentIndex = 0
                }
                Accessible.name: "My presets"
            }
            HudButton { text: "Save as my preset…"; height: 32; onClicked: { presetName.text = ""; saveDialog.open() } }
            SluiceSwitch {
                text: "Hear my original microphone"
                checked: root.ps.preview === "original"
                onToggled: { root.mixer.set_preview(root.channel.id, checked ? "original" : ""); root.psTick++ }
                Accessible.description: "Turns the whole chain off for a moment so you can compare; it is not saved"
            }
        }
        Text {
            visible: root.channel && (root.channel.effects || []).length === 0
            text: "No effects yet. Add one, or put in the voice chain for a microphone."
            color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        }
        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 10
            model: root.effectIds
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar {}
            delegate: Rectangle {
                id: card
                required property string modelData   // the effect's id (the list changes only when effects are added, removed or moved)
                required property int index
                readonly property var fx: root.effectById(modelData)
                width: list.width - 12
                height: column.implicitHeight + 24
                radius: Theme.clean ? 12 : 0
                color: Theme.clean ? "#22252c" : "#0f141b"
                border.color: Theme.edge
                opacity: fx.bypass ? 0.6 : 1
                Column {
                    id: column
                    x: 12; y: 12
                    width: parent.width - 24
                    spacing: 6
                    RowLayout {
                        width: parent.width
                        SluiceSwitch {
                            checked: !fx.bypass
                            onToggled: root.mixer.set_effect_bypass(root.channel.id, fx.id, !checked)
                            Accessible.name: fx.name + (checked ? " on" : " off")
                        }
                        Text { text: fx.name; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(15); font.weight: Font.DemiBold; Layout.fillWidth: true }
                        Text {
                            property real taken: root.activity[fx.id] || 0
                            visible: taken < -0.5
                            text: taken.toFixed(1).replace("-", "−") + " dB now"
                            color: Theme.live; font.family: Theme.monoFamily; font.pixelSize: Theme.px(11)
                        }
                        HudButton { text: "↑"; width: 32; enabled: index > 0; onClicked: root.edit("move_effect", [root.channel.id, fx.id, -1]); Accessible.name: "Move " + fx.name + " up" }
                        HudButton { text: "↓"; width: 32; onClicked: root.edit("move_effect", [root.channel.id, fx.id, 1]); Accessible.name: "Move " + fx.name + " down" }
                        HudButton { text: "Remove"; tone: Theme.mute; onClicked: root.edit("remove_effect", [root.channel.id, fx.id]) }
                    }
                    Text { width: parent.width; wrapMode: Text.WordWrap; text: root.hints[fx.type] || ""; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
                    // Measure my room (the gate and the Noise Reducer), its echo (the Echo Reducer), and the voice level
                    Flow {
                        width: parent.width
                        spacing: 8
                        visible: ["noise_gate", "echo_reducer", "noise_reducer", "compressor"].indexOf(fx.type) >= 0
                        HudButton { visible: fx.type === "noise_gate"; text: "Measure my room…"; tone: Theme.listen; onClicked: measureDialog.begin("room", root.channel) }
                        HudButton { visible: fx.type === "echo_reducer"; text: "Measure my room's echo…"; tone: Theme.listen; onClicked: measureDialog.begin("echo", root.channel) }
                        // Compare: both reducers off for a moment and back, to hear what they do (not saved)
                        SluiceCheck {
                            visible: fx.type === "echo_reducer" || fx.type === "noise_reducer"
                            text: "Compare (both reducers off)"
                            checked: root.ps.preview === "compare"
                            onToggled: { root.mixer.set_preview(root.channel.id, checked ? "compare" : ""); root.psTick++ }
                        }
                        HudButton { visible: fx.type === "noise_gate" || fx.type === "compressor"; text: "Check my voice level…"; onClicked: measureDialog.begin("voice", root.channel) }
                    }
                    Repeater {
                        model: root.specs[fx.type] || []
                        RowLayout {
                            required property var modelData
                            property var effect: card.fx
                            width: column.width
                            Text { text: modelData[1]; color: Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); Layout.preferredWidth: 130 }
                            Slider {
                                id: slider
                                Layout.fillWidth: true
                                from: modelData[2]; to: modelData[3]
                                stepSize: modelData[5] === "choice" ? 1 : 0
                                snapMode: modelData[5] === "choice" ? Slider.SnapAlways : Slider.NoSnap
                                // (kept to the setting except while you drag it: the card is no longer made again on every change)
                                Binding on value { when: !slider.pressed; value: root.value(effect, modelData); restoreMode: Binding.RestoreNone }
                                onMoved: root.edit("set_effect_param", [root.channel.id, effect.id, modelData[0], value])
                                Accessible.name: effect.name + " " + modelData[1]
                            }
                            Text { text: root.shown(slider.value, modelData); color: Theme.text; font.family: Theme.monoFamily; font.pixelSize: Theme.px(12); Layout.preferredWidth: 90; horizontalAlignment: Text.AlignRight }
                        }
                    }
                }
            }
        }
    }
    SluiceDialog {
        id: saveDialog
        parent: picture
        title: "Save as my preset"
        Text { width: saveDialog.availableWidth; wrapMode: Text.WordWrap; text: "Keeps every effect on this channel as it is now, the gate threshold and the Gain too."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
        TextField { id: presetName; width: saveDialog.availableWidth; placeholderText: "Name (Late night, Podcast…)"; onAccepted: saveButton.clicked() }
        Text { id: savedNote; visible: text !== ""; width: saveDialog.availableWidth; wrapMode: Text.WordWrap; color: Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
        buttons: [
            HudButton { text: "Delete it"; visible: (root.ps.mine || []).indexOf(presetName.text.trim()) >= 0; tone: Theme.mute; onClicked: { root.mixer.delete_preset(presetName.text.trim()); root.psTick++; saveDialog.close() } },
            HudButton { text: "Cancel"; onClicked: saveDialog.close() },
            HudButton { id: saveButton; text: "Save"; tone: Theme.listen; enabled: presetName.text.trim().length > 0; onClicked: { savedNote.text = root.mixer.save_preset(root.channel.id, presetName.text); root.psTick++; if (savedNote.text.indexOf("Kept") === 0) saveDialog.close() } }
        ]
    }
    MeasureDialog { id: measureDialog; parent: picture; mixer: root.mixer; effects: root.channel ? (root.channel.effects || []) : [] }
}
}
