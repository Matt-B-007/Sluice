// SPDX-License-Identifier: GPL-3.0-or-later
// The mic card (0.16.0-beta.1), the left column of the mixer: your microphone's circle (You outside: whether you hear
// yourself; Stream inside), what the microphone hears (In) and what leaves it after the voice settings (Out), and the
// voice: a style, three dials (Noise, Tone, Steady) and Advanced for every other setting. At the bottom: Mute mic, Tune
// my mic, Hold to compare and Hear myself. (The Voice tab and the Effects window went in 0.16.0-beta.1.)
import QtQuick
import Sluice

Card {
    id: root
    property var channel: null
    property var levels: ({})
    property var mixer: null
    // (for the window test, 0.16.0-beta.2) the buttons below the dials' words, not on them
    readonly property bool overlaps: knobs.y + knobs.height > actions.y + 1
    property string previewAfter: ""      // what Hold to compare goes back to ("solo:<id>" while a part is soloed)
    property bool micMuted: false
    property var activity: ({})
    property var sourceList: []
    property bool advancedOpen: false
    property int voiceTick: 0                // bumped when the settings change, to read the dials again
    property bool compact: false
    readonly property bool tight: height < 430   // (0.16.0-beta.7: the smallest windows: a slimmer Listen button)
    signal advancedRequested()
    signal inputsRequested()
    signal tuneRequested()
    signal listenTurnedOn()   // (0.16.0-beta.6: for the note said the first time)
    // (0.16.0-beta.3) a new install starts with noise removal off; this says so until Noise is turned or Tune my mic runs
    property bool noiseNoteSeen: true
    signal hearRequested()
    property string hearState: "idle"
    index: "00"
    title: "Mic"
    selected: advancedOpen
    // (0.16.0-beta.2) the card's size factor also fits its height: in a window 600 pixels high its buttons sat on top of the
    // Noise, Tone and Steady words. Everything above the buttons is about 396·s + 94 pixels high; the buttons, their gap
    // and the margin are the rest.
    readonly property real s: Math.min(compact ? 0.75 : 1, Math.max(0.5, (height - 120 - (compact ? 58 : 26)) / 396))
    pad: Math.round(16 * s)
    readonly property var effects: channel ? (channel.effects || []) : []
    readonly property var voice: { voiceTick; return root.channel && root.mixer ? JSON.parse(root.mixer.voice(root.channel.id) || "{}") : ({}) }
    readonly property var presets: { voiceTick; return root.channel && root.mixer ? JSON.parse(root.mixer.presets(root.channel.id) || "{}") : ({}) }
    function effectOf(type) { return effects.find(function(e) { return e.type === type && !e.bypass }) || null }
    function taken(type) { var e = effectOf(type); return e ? (root.activity[e.id] || 0) : 0 }
    function dbWords(db) { return (db < -0.05 ? "−" : "") + Math.abs(db).toFixed(0) + " dB" }

    Text {   // the microphone (click: choose it)
        anchors.right: parent.right; anchors.rightMargin: root.pad
        y: root.pad
        width: Math.min(implicitWidth, root.width / 2)
        elide: Text.ElideRight
        horizontalAlignment: Text.AlignRight
        text: root.channel ? ((root.channel.devices || [])[0] ? root.sourceName(root.channel.devices[0]) : "Default mic") + " ⌄" : "Add a microphone ⌄"
        color: devMouse.containsMouse ? Theme.you : Theme.dim
        font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
        MouseArea { id: devMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.inputsRequested() }
        Accessible.role: Accessible.Button
        Accessible.name: "Choose the microphone"
    }
    function sourceName(name) {
        for (var i = 0; i < sourceList.length; i++) if (sourceList[i][0] === name) return sourceList[i][1]
        return name.replace(/^alsa_input\./, "").replace(/\.(analog|multichannel).*$/, "").replace(/_/g, " ")
    }
    LevelDial {
        id: dial
        objectName: root.channel ? "dial-" + root.channel.id : "dial-mic"
        width: 2 * (94 * root.s + 7); height: width
        x: root.width / 2 - width / 2
        y: 142 * root.s - height / 2
        thickness: 14 * root.s
        ringGap: 6 * root.s
        numberSize: 28 * root.s
        youDb: root.channel && root.channel.levels && root.channel.levels.monitor !== undefined ? root.channel.levels.monitor : 0
        streamDb: root.channel && root.channel.levels && root.channel.levels.stream !== undefined ? root.channel.levels.stream : 0
        youMuted: root.micMuted || !!(root.channel && root.channel.mutes && root.channel.mutes.monitor)
        streamMuted: root.micMuted || !!(root.channel && root.channel.mutes && root.channel.mutes.stream)
        mutedWord: root.micMuted
        youMuteColor: root.micMuted ? Theme.red : Theme.faint
        linked: !!(root.channel && root.channel.linked)
        youLive: root.levels.monitor || 0
        streamLive: root.levels.stream || 0
        caption: "Microphone"
        mixer: root.mixer
        onMoved: function(which, db) { if (root.mixer && root.channel) root.mixer.set_level(root.channel.id, which, db) }
    }
    // (0.16.0-beta.6) Listen: the white ring, what you hear of yourself, as a switch; off is the usual state (the mic card had
    // no way to it: every other card's buttons show when pointed at, the mic card's did not include it)
    readonly property bool listening: !!(root.channel && root.channel.mutes && !root.channel.mutes.monitor) && !root.micMuted
    Row {
        id: streamLine
        anchors.horizontalCenter: parent.horizontalCenter
        y: dial.y + dial.height / 2 + 94 * root.s + 4
        spacing: 10 * root.s
        HudButton {
            id: listenButton
            anchors.verticalCenter: parent.verticalCenter
            height: root.tight ? 17 : 22; width: 96; fontSize: root.tight ? 9.5 : 10.5
            text: root.listening ? "Listen · on" : "Listen · off"
            tone: root.listening ? Theme.you : Theme.dim
            checkable: true; checked: root.listening
            // (not while the microphone is muted: it said "off" whatever was set, so a click there turned listening on
            // unseen, and unmuting the microphone later had you hear yourself)
            enabled: !root.micMuted
            opacity: enabled ? 1 : 0.45
            onClicked: {
                if (!root.mixer || !root.channel) return
                var on = !root.listening
                root.mixer.set_mute(root.channel.id, "monitor", !on)
                if (on) root.listenTurnedOn()
            }
            Accessible.name: root.listening ? "Listening to yourself: on" : "Listening to yourself: off"
        }
        // (0.16.0-beta.8) the Stream level is the button that mutes it: the mic card had only Shift+M for that. Voice chats
        // still hear you; Mute mic, below, is for everyone.
        HudButton {
            id: streamButton
            objectName: "mic-stream-mute"
            readonly property bool off: !!(root.channel && root.channel.mutes && root.channel.mutes.stream)
            anchors.verticalCenter: parent.verticalCenter
            height: listenButton.height; width: 136; fontSize: listenButton.fontSize
            text: off || root.micMuted ? "Stream muted" : "Stream " + Theme.pctNumber(dial.shownStream) + "% · " + Theme.dbText(dial.shownStream)
            tone: off || root.micMuted ? Theme.red : Theme.stream
            checkable: true; checked: off
            enabled: !root.micMuted
            opacity: enabled ? 1 : 0.45
            onClicked: if (root.mixer && root.channel) root.mixer.set_mute(root.channel.id, "stream", !off)
            Accessible.name: off ? "Unmute yourself on the stream" : "Mute yourself on the stream"
        }
    }
    // In and Out: thin bars, with the gate's threshold marked on In
    Column {
        id: meters
        // (0.16.0-beta.7: clear of the Listen button, which In touched in a compact window)
        x: root.pad; y: streamLine.y + Math.max(listenButton.height + (root.tight ? 1 : 8), 32 * root.s)
        width: root.width - 2 * root.pad
        spacing: 10 * root.s
        Repeater {
            model: [["In", "__in", Theme.you], ["Out", "__out", Theme.stream]]
            Item {
                required property var modelData
                width: meters.width; height: 12
                readonly property real db: root.levels[modelData[1]] !== undefined ? root.levels[modelData[1]] : -90
                function frac(d) { return Math.max(0, Math.min(1, (d + 60) / 60)) }
                Text { text: modelData[0]; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11); anchors.verticalCenter: parent.verticalCenter }
                Rectangle {
                    id: track
                    x: 40; anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 40 - 56; height: 3; radius: 1.5
                    color: Qt.rgba(Qt.color(modelData[2]).r, Qt.color(modelData[2]).g, Qt.color(modelData[2]).b, 0.12)
                    Rectangle { width: parent.width * parent.parent.frac(parent.parent.db); height: 3; radius: 1.5; color: modelData[2] }
                }
                Rectangle {   // the gate opens above here
                    visible: modelData[1] === "__in" && root.effectOf("noise_gate") !== null
                    x: track.x + track.width * parent.frac((root.effectOf("noise_gate") || { params: {} }).params.threshold_db !== undefined ? root.effectOf("noise_gate").params.threshold_db : -40) - 0.5
                    anchors.verticalCenter: parent.verticalCenter
                    width: 1; height: 11; color: "#ffffff"
                }
                Text {
                    anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                    text: parent.db <= -60 ? "−∞ dB" : Math.round(parent.db).toString().replace("-", "−") + " dB"
                    color: Theme.dim; font.family: Theme.monoFamily; font.pixelSize: Theme.px(10)
                }
            }
        }
    }
    // the voice
    Item {
        id: voiceHead
        x: root.pad; y: meters.y + meters.height + 22 * root.s
        width: root.width - 2 * root.pad; height: 30
        Rectangle { width: parent.width; height: 1; color: Theme.line }
        Text { y: 15; text: "VOICE"; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11); font.letterSpacing: 2.6 }
        SluiceCombo {
            id: styleBox
            x: 56; y: 9; height: 24
            width: Math.min(170, parent.width - 56 - advanced.width - 12)
            readonly property var names: (root.presets.styles || []).map(function(p) { return p[0] }).concat(root.presets.mine || [])
            model: names
            displayText: root.voice.style ? root.voice.style : (root.voice.base_style ? root.voice.base_style + " (changed)" : "Your own")
            selected: names.indexOf(root.voice.style || "")
            onActivated: function(i) {
                var mine = i >= (root.presets.styles || []).length
                if (root.mixer && root.channel) root.mixer.apply_preset(root.channel.id, mine ? "mine" : "style", names[i])
            }
            Accessible.name: "Voice style"
        }
        Text {
            id: advanced
            anchors.right: parent.right; y: 13
            text: root.advancedOpen ? "Advanced ‹" : "Advanced ›"
            color: root.advancedOpen ? Theme.stream : (advMouse.containsMouse ? Theme.you : Theme.text2)
            font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
            MouseArea { id: advMouse; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.advancedRequested() }
            Accessible.role: Accessible.Button
            Accessible.name: "Advanced voice settings"
        }
    }
    Row {
        id: knobs
        x: root.pad; y: voiceHead.y + 44 * root.s
        readonly property real w: (root.width - 2 * root.pad) / 3
        VoiceKnob {
            width: knobs.w; r: 26 * root.s
            name: "Noise"
            choices: [["off", "Off"], ["low", "Low"], ["high", "High"]]
            value: root.voice.noise || "off"
            doing: root.taken("noise_reducer") < -1 ? "cutting " + root.dbWords(root.taken("noise_reducer")) : root.taken("noise_gate") < -6 ? "quiet between words" : ""
            onPicked: function(v) {
                if (!root.mixer || !root.channel) return
                root.mixer.apply_preset(root.channel.id, "room", v === "off" ? "Quiet" : v === "low" ? "Normal" : "Noisy")
                root.mixer.edit("mark_seen", JSON.stringify(["noise-chosen"]))
            }
        }
        VoiceKnob {
            width: knobs.w; r: 26 * root.s
            name: "Tone"
            kind: "tilt"
            value: root.voice.tone || 0
            word: !root.voice.has_eq ? "off" : root.voice.tone_custom ? "Custom" : root.voice.tone <= -3 ? "warmer" : root.voice.tone < -0.4 ? "a little warmer" : root.voice.tone >= 3 ? "brighter" : root.voice.tone > 0.4 ? "a little brighter" : "neutral"
            doing: root.taken("deesser") < -1 ? "softening S " + root.dbWords(root.taken("deesser")) : ""
            onPicked: function(v) { if (root.mixer && root.channel) root.mixer.edit("set_tone", JSON.stringify([root.channel.id, v])) }
        }
        VoiceKnob {
            width: knobs.w; r: 26 * root.s
            name: "Steady"
            kind: "toggle"
            value: !!root.voice.steady
            doing: root.taken("compressor") < -1 ? "evening out " + root.dbWords(root.taken("compressor")) : ""
            onPicked: function(v) { if (root.mixer && root.channel) root.mixer.edit("set_steady", JSON.stringify([root.channel.id, v ? 1 : 0])) }
        }
    }
    Text {
        id: noiseNote
        x: root.pad; y: knobs.y + knobs.height + 4 * root.s
        width: root.width - 2 * root.pad
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap; maximumLineCount: 2
        // (shown only where it fits above the buttons)
        visible: !root.noiseNoteSeen && (root.voice.noise || "off") === "off" && y + height <= actions.y - 2
        text: "Noise removal is off · turn Noise up for a noisy room"
        color: Theme.text2
        font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
    }
    // Mute mic, Tune my mic, Hold to compare, Play back 5 s (0.16.0-beta.6: was "Hear myself", which sounded like Listen)
    Grid {
        id: actions
        x: root.pad
        y: root.height - root.pad - height
        spacing: 6
        // (0.16.0-beta.4: two rows also in a narrowed card, where four were cut off: "Tune my …")
        // (0.16.0-beta.7: and in a card with the height for it: "Play back 5…")
        readonly property bool twoRows: root.compact || root.width < 370 || root.height >= 560
        columns: actions.twoRows ? 2 : 4
        readonly property real w: actions.twoRows ? 2 * (root.width - 2 * root.pad - 6) : root.width - 2 * root.pad - 18
        HudButton {
            width: actions.twoRows ? actions.w / 4 : actions.w * 0.15; height: 26; fontSize: 11
            text: root.micMuted ? "Muted" : "Mute"; tone: root.micMuted ? Theme.red : Theme.text; checked: root.micMuted
            onClicked: if (root.mixer) root.mixer.set_mic_muted(!root.micMuted)
            Accessible.name: root.micMuted ? "Unmute the microphone" : "Mute the microphone"
        }
        HudButton {
            width: actions.twoRows ? actions.w / 4 : actions.w * 0.24; height: 26; fontSize: 11
            text: "Tune my mic"; checked: true
            onClicked: root.tuneRequested()
        }
        HudButton {
            width: actions.twoRows ? actions.w / 4 : actions.w * 0.31; height: 26; fontSize: 11
            text: compareMouse.pressed ? "Hearing it off…" : "Hold to compare"
            MouseArea {
                id: compareMouse
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onPressed: if (root.mixer && root.channel) root.mixer.set_preview(root.channel.id, "original")
                // (0.16.0-beta.2) letting go goes back to what was on before, a Solo included: it was switched off,
                // while the status bar still said Solo
                onReleased: if (root.mixer && root.channel) root.mixer.set_preview(root.channel.id, root.previewAfter)
                onCanceled: if (root.mixer && root.channel) root.mixer.set_preview(root.channel.id, root.previewAfter)
            }
            Accessible.name: "Hold to hear your microphone without the voice settings"
        }
        HudButton {
            width: actions.twoRows ? actions.w / 4 : actions.w * 0.30; height: 26; fontSize: 11
            text: root.hearState === "recording" ? "● Talk now…" : root.hearState === "playing" ? "▶ Playing…" : "▶ Play back 5 s"
            tone: root.hearState === "recording" ? Theme.stream : Theme.text
            onClicked: root.hearRequested()
            Accessible.name: "Play back 5 s: record five seconds, then play them back"
        }
    }
}
