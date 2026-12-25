// SPDX-License-Identifier: GPL-3.0-or-later
// Measure my room, Measure my room's echo, Check my voice level (0.15.0-beta.17): what to
// do, then listening (a bar fills), then what was found, with a button to use it.
import QtQuick
import Sluice

SluiceDialog {
    id: root
    property var mixer: null
    property var effects: []
    property string kind: "room"           // "room", "echo" or "voice"
    property var channel: null
    property string step: "intro"          // "intro", "listening", "result", "message"
    property var found: ({})
    property real progress: 0
    property string text: ""
    dialogWidth: Math.min(560, parent ? parent.width - 60 : 560)
    // Tune my mic (0.15.0-beta.29): the three measurements one after another, as one walk-through. The steps whose
    // effect is not on the channel are left out; each can be used or skipped.
    property var queue: []
    property int stepNo: 0
    property int steps: 0
    readonly property string what: kind === "echo" ? "Your room's echo" : kind === "voice" ? "Your voice" : "Your room's noise"
    title: steps > 1 ? "Tune my mic, " + stepNo + " of " + steps + ": " + what.charAt(0).toLowerCase() + what.slice(1) : what

    function begin(k, ch) { kind = k; channel = ch; step = "intro"; found = ({}); text = introText(); open() }
    function tune(ch) {
        var fx = (ch && ch.effects) || []
        function has(t) { return fx.some(function(e) { return e.type === t }) }
        var q = []
        if (has("noise_gate") || has("noise_reducer")) q.push("room")
        if (has("echo_reducer")) q.push("echo")
        q.push("voice")
        steps = q.length; stepNo = 1; queue = q.slice(1)
        begin(q[0], ch)
    }
    // the next step of Tune my mic, or close
    function next() {
        if (queue.length) { var q = queue.slice(); var k = q.shift(); queue = q; stepNo++; begin(k, channel) }
        else { steps = 0; close() }
    }
    function effect(type) { for (var i = 0; i < effects.length; i++) if (effects[i].type === type) return effects[i]; return null }
    function param(e, key, dflt) { return e && e.params && e.params[key] !== undefined ? e.params[key] : dflt }

    function introText() {
        if (kind === "echo")
            return "Press Start, wait a moment, then clap your hands once, sharply, close to the microphone, and stay quiet " +
                   "until the bar is full (4 seconds). Sluice measures how long the echo takes to die away.\n\n" +
                   "Turn the fan or air conditioner off if you can: the quieter the room, the better the measurement. In a " +
                   "loud room it will tell you if the clap was not clear enough."
        if (kind === "voice")
            return "Press Start, then talk in your normal voice, as if you were on a call, for 6 seconds. Read something out " +
                   "loud if you like.\n\nSluice measures how loud your voice is at the microphone, before any effect, and " +
                   "tells you how much to raise or lower the level. With too quiet a voice, Steady level has nothing " +
                   "to do, and the noise is relatively louder."
        return "Leave your usual background noise on (the fan, the air conditioner, the TV) and stay quiet, with no talking, " +
               "while Sluice listens to this microphone for 5 seconds.\n\nIt then sets the gate just above that noise, so the " +
               "room is quiet between your words, and noise removal starts from it too."
    }
    function listeningText() {
        return kind === "echo" ? "Listening… clap once, then stay quiet." : kind === "voice" ? "Listening… please keep talking."
                                                                            : "Listening… please stay quiet."
    }
    function question(r) {
        if (kind === "echo") return "\nRoom echo time is now " + Number(param(effect("echo_reducer"), "reverb_time", 0.6)).toFixed(1) +
                                    " s. Set it to " + r.value.toFixed(1) + " s?"
        if (kind === "voice") return "\n" + (r.value > 0 ? "Add " : "Take off ") + Math.abs(r.value).toFixed(0) +
                                     " dB now? (It is Input level in Fine-tune.)"
        return "\nThe gate now opens above " + Number(param(effect("noise_gate"), "threshold_db", -40)).toFixed(1) + " dB. Set it to " +
               r.value.toFixed(1) + " dB?"
    }
    function useLabel(r) {
        if (r.quiet_fallback) return "Use the quiet-room setting (" + r.value.toFixed(0) + " dB)"
        if (kind === "echo") return "Use " + r.value.toFixed(1) + " s"
        if (kind === "voice") return (r.value > 0 ? "Add " : "Take off ") + Math.abs(r.value).toFixed(0) + " dB"
        return "Use " + r.value.toFixed(1) + " dB"
    }

    function start() {
        var why = mixer ? mixer.measure_start(kind, channel ? channel.id : "") : "Sluice is not ready."
        if (why) { step = "message"; text = why; return }
        step = "listening"; progress = 0; text = listeningText()
        poll.start()
    }
    function stop() { if (step === "listening" && mixer) mixer.measure_cancel(); poll.stop() }
    onClosed: stop()

    Timer {
        id: poll
        interval: 50; repeat: true
        onTriggered: {
            var s = JSON.parse(root.mixer.measure_state() || "{}")
            if (s.state === "listening") { root.progress = s.progress || 0; return }
            stop()
            if (s.state !== "done") { root.step = "message"; root.text = "The measurement stopped. Please try again."; return }
            root.found = s.result || ({})
            root.text = root.found.message + (root.found.usable ? "\n" + root.question(root.found) : "")
            root.step = (root.found.usable || root.found.quiet_fallback) ? "result" : "message"
        }
    }

    Text {
        width: root.availableWidth
        text: root.text
        wrapMode: Text.WordWrap
        color: Theme.text2
        font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
    }
    Rectangle {   // the bar, while listening
        visible: root.step === "listening"
        width: root.availableWidth; height: 16
        radius: 4; color: Theme.well; border.color: "#1cffffff"
        Rectangle { x: 1; y: 1; width: (parent.width - 2) * root.progress; height: 14; radius: 3; color: Theme.text }
        Row { anchors.fill: parent; clip: true; Repeater { model: Math.max(0, Math.ceil(parent.width / 9)); Item { width: 9; height: 16; Rectangle { x: 6; width: 3; height: 16; color: Theme.well } } } }
        Accessible.role: Accessible.ProgressBar
        Accessible.name: "Listening, " + Math.round(root.progress * 100) + "%"
    }
    buttons: [
        HudButton {
            text: root.step === "listening" ? "Stop" : root.step === "result" ? "Not now" : root.step === "intro" ? "Cancel" : "Close"
            onClicked: { root.queue = []; root.steps = 0; root.close() }
        },
        HudButton {
            visible: root.queue.length > 0 && root.step !== "listening"
            text: "Skip this step"
            onClicked: root.next()
        },
        HudButton {
            visible: root.step === "intro" || root.step === "message" || (root.step === "result" && !!root.found.quiet_fallback)
            text: root.step === "intro" ? "Start listening" : "Try again"
            checked: root.step === "intro"
            onClicked: root.start()
        },
        HudButton {
            visible: root.step === "result"
            text: root.step === "result" ? root.useLabel(root.found) : ""
            checked: true
            onClicked: { var said = root.mixer.measure_use(); if (said) root.used(said); root.next() }
        }
    ]
    signal used(string message)
}
