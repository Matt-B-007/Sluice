// SPDX-License-Identifier: GPL-3.0-or-later
// The side panel of your microphone (0.16.0-beta.10): who hears you, each with its own mute (you, your stream, voice chats), one
// button that mutes you for all of them, and the voice: a style, noise removal, tone, a steady level, Tune my mic, Play back
// and Fine-tune.
import QtQuick
import Sluice

Column {
    id: root
    property var win: null
    readonly property var channel: win.micChannel
    readonly property var mixer: win.mixer
    readonly property string cid: channel ? channel.id : ""
    readonly property var voice: { win.settingsTick; return channel ? JSON.parse(mixer.voice(cid) || "{}") : ({}) }
    readonly property var presets: { win.settingsTick; return channel ? JSON.parse(mixer.presets(cid) || "{}") : ({}) }
    readonly property var effects: channel ? (channel.effects || []) : []
    readonly property var activity: win.engineLive.activity || ({})
    readonly property bool closes: false
    signal menuAsked(Item from)
    function effectOf(type) { return effects.find(function(e) { return e.type === type && !e.bypass }) || null }
    function taken(type) { var e = effectOf(type); return e ? (activity[e.id] || 0) : 0 }
    function dbWords(db) { return Math.abs(db).toFixed(0) + " dB" }
    spacing: 0

    component Head: Words { topPadding: 16; bottomPadding: 5; size: 12; weight: 1; color: Theme.dim }
    component Row_: Item {
        id: r
        property string name: ""
        property string doing: ""
        default property alias control: right.data
        width: root.width; height: Theme.px(35)
        Column {
            anchors.verticalCenter: parent.verticalCenter
            Words { text: r.name }
            Words { visible: r.doing !== ""; text: r.doing; size: 10.5; color: Theme.streamText }
        }
        Item { id: right; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: childrenRect.width; height: childrenRect.height }
    }

    Words { topPadding: 14; bottomPadding: 4; text: "Where my voice goes"; size: 12; weight: 1; color: Theme.dim }
    Repeater {
        model: [["monitor", "headphones", "My headphones", "Hear myself"], ["stream", "radio", "My stream", "Everyone watching"], ["chat", "message-circle", "Voice chat", "Discord and games"]]
        Item {
            id: who
            required property var modelData
            required property int index
            readonly property bool off: !!(root.channel && root.channel.mutes && root.channel.mutes[modelData[0]])
            width: root.width; height: Theme.px(48)
            Rectangle { visible: who.index > 0; width: parent.width; height: 1; color: Theme.line }
            Icon { anchors.verticalCenter: parent.verticalCenter; name: who.modelData[1]; size: 17; color: Theme.dim }
            Column {
                x: Theme.px(28); anchors.verticalCenter: parent.verticalCenter
                Words { text: who.modelData[2] }
                Words { text: who.modelData[3]; size: 12; color: Theme.dim }
            }
            HudButton {
                objectName: "mic-mute-" + who.modelData[0]
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                width: Theme.px(92); height: Theme.px(28)
                icon: who.off || root.win.micMuted ? "volume-x" : "volume-2"
                text: who.off || root.win.micMuted ? "Muted" : "Mute"
                tone: who.modelData[0] === "monitor" || !(who.off || root.win.micMuted) ? Theme.text : Theme.stream
                checkable: true; checked: who.off || root.win.micMuted
                quiet: who.modelData[0] === "monitor"     // (not hearing yourself is how most people have it)
                // (not while the microphone is muted for everyone: a click there changed something unseen, and unmuting
                // later had you hear yourself: 0.16.0-beta.6)
                enabled: !root.win.micMuted && !!root.channel
                onClicked: {
                    root.mixer.set_mute(root.cid, who.modelData[0], !who.off)
                    if (who.modelData[0] === "monitor" && who.off) root.win.listenTurnedOn()
                }
                Accessible.name: who.modelData[2] + ": " + (who.off ? "unmute" : "mute")
            }
        }
    }
    Item { width: 1; height: 8 }
    HudButton {
        objectName: "mute-everywhere"
        width: root.width; height: Theme.px(36)
        icon: root.win.micMuted ? "mic" : "mic-off"
        text: root.win.micMuted ? "Muted everywhere: unmute" : "Mute me everywhere"
        checked: root.win.micMuted; tone: root.win.micMuted ? Theme.stream : Theme.text
        onClicked: root.win.setMicMuted(!root.win.micMuted)
    }
    Head { text: "My voice" }
    Repeater {
        model: [["In", "__in"], ["Out", "__out"]]
        Item {
            id: io
            required property var modelData
            readonly property real db: root.win.levels[modelData[1]] !== undefined ? root.win.levels[modelData[1]] : -90
            function frac(d) { return Math.max(0, Math.min(1, (d + 60) / 60)) }
            width: root.width; height: 22
            MeterFall { id: fall; live: io.frac(io.db) }
            Words { anchors.verticalCenter: parent.verticalCenter; text: io.modelData[0]; size: 12; color: Theme.dim }
            Rectangle {
                id: bar
                x: 34; width: parent.width - 34 - 60; height: 6; radius: 3; anchors.verticalCenter: parent.verticalCenter
                color: Theme.well; border.color: "#1cffffff"
                Rectangle { width: parent.width * fall.shown; height: 6; radius: 3; color: Theme.text }
                Rectangle {   // the gate opens above here
                    visible: io.modelData[1] === "__in" && root.effectOf("noise_gate") !== null
                    x: bar.width * io.frac((root.effectOf("noise_gate") || { params: {} }).params.threshold_db !== undefined ? root.effectOf("noise_gate").params.threshold_db : -40) - 1
                    y: -3; width: 2; height: 12; color: Theme.stream
                }
            }
            Words { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; size: 12; color: Theme.dim; text: io.db <= -60 ? "−∞ dB" : Math.round(io.db).toString().replace("-", "−") + " dB" }
        }
    }
    Row_ {
        name: "Style"
        SluiceCombo {
            width: Theme.px(136); height: Theme.px(28)
            readonly property var names: (root.presets.styles || []).map(function(p) { return p[0] }).concat(root.presets.mine || [])
            model: names
            displayText: root.voice.style ? root.voice.style : (root.voice.base_style ? root.voice.base_style + ", changed" : "Your own")
            selected: names.indexOf(root.voice.style || "")
            onActivated: function(i) { if (root.channel) root.mixer.apply_preset(root.cid, i >= (root.presets.styles || []).length ? "mine" : "style", names[i]) }
            Accessible.name: "Voice style"
        }
    }
    Row_ {
        name: "Noise removal"
        // (the gate works with noise removal off too; "quiet between words" beside "Off" said two things)
        doing: (root.voice.noise || "off") === "off" ? "" : root.taken("noise_reducer") < -1 ? "cutting " + root.dbWords(root.taken("noise_reducer")) : root.taken("noise_gate") < -6 ? "quiet between words" : ""
        SegButtons {
            tight: true
            options: [["off", "Off"], ["low", "Low"], ["high", "High"]]
            current: root.voice.noise || "off"
            onPicked: function(v) {
                if (!root.channel) return
                root.mixer.apply_preset(root.cid, "room", v === "off" ? "Quiet" : v === "low" ? "Normal" : "Noisy")
                root.mixer.edit("mark_seen", JSON.stringify(["noise-chosen"]))
            }
        }
    }
    // (0.16.0-beta.3) a new install starts with noise removal off; this says so until it is chosen or Tune my mic runs
    Words {
        visible: (root.win.settings.hints_seen || []).indexOf("noise-chosen") < 0 && (root.voice.noise || "off") === "off"
        width: root.width; wrapMode: Text.WordWrap; bottomPadding: 4
        text: "It is off to begin with. Turn it on for a noisy room."; size: 11.5; color: Theme.dim
    }
    Row_ {
        name: "Tone"
        doing: root.taken("deesser") < -1 ? "softening S sounds" : root.voice.tone_custom ? "set in Fine-tune" : ""
        Column {
            width: Theme.px(150)
            spacing: 0
            PlainSlider {
                width: parent.width; height: 16
                from: -6; to: 6; stepSize: 0.5; centred: true
                value: root.voice.tone || 0
                mixer: root.mixer
                onMoved: function(v) { if (root.channel) root.mixer.edit("set_tone", JSON.stringify([root.cid, v])) }
                Accessible.name: "Tone, from warmer to brighter"
            }
            Item { width: parent.width; height: 13
                Words { text: "Warmer"; size: 10.5; color: Theme.dim }
                Words { anchors.right: parent.right; text: "Brighter"; size: 10.5; color: Theme.dim }
            }
        }
    }
    Row_ {
        name: "Steady level"
        doing: root.taken("compressor") < -1 ? "evening out " + root.dbWords(root.taken("compressor")) : ""
        SluiceSwitch { checked: !!root.voice.steady; onToggled: root.mixer.edit("set_steady", JSON.stringify([root.cid, checked ? 1 : 0])); Accessible.name: "Steady level" }
    }
    Row {
        topPadding: 6; spacing: 8
        HudButton { width: (root.width - 8) / 2; height: Theme.px(28); text: "Tune my mic"; onClicked: root.win.tuneMic() }
        HudButton {
            width: (root.width - 8) / 2; height: Theme.px(28)
            enabled: !(root.win.hearStream && root.win.hearState !== "idle")     // (Get ready plays your stream)
            text: !enabled ? "Play back 5 s" : root.win.hearState === "recording" ? "Talk now…" : root.win.hearState === "playing" ? "Playing…" : "Play back 5 s"
            tone: enabled && root.win.hearState === "recording" ? Theme.stream : Theme.text
            onClicked: root.win.hearMyself()
            Accessible.name: "Play back 5 s: record five seconds, then play them back"
        }
    }
    PanelLine { readonly property bool here: root.win.tuning === root.cid && root.cid !== ""; visible: !here; icon: here ? "arrow-left" : "sliders-horizontal"; text: here ? "Back to the mixer" : "Fine-tune my voice"; opens: !here; onClicked: root.win.toggleTuning(root.channel) }
}
