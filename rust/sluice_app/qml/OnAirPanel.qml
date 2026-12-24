// SPDX-License-Identifier: GPL-3.0-or-later
// On Air: what your stream gets right now, at a glance, and the two mutes that matter
// while live: your microphone, and the whole Stream.
import QtQuick
import QtQuick.Controls
import Sluice

SluiceDialog {
    id: root
    property var mixer: null
    property var settings: ({})
    property var live: ({})
    signal hearChanged(bool on)
    readonly property var stream: (settings.mixes || []).find(function(m) { return m.id === "stream" }) || null
    readonly property bool micMuted: !!live.mic_muted
    // (0.16.0-beta.8) muted for your audience only: the panel said your microphone was live
    readonly property var mic: (settings.channels || []).find(function(c) { return (c.devices || []).length > 0 }) || null
    readonly property bool micOffStream: !!(mic && mic.mutes && mic.mutes.stream) || !!(stream && stream.mute)
    property var obs: ({})
    // OBS's state, five times a second while the panel is open (its sources' levels move). The rows are made from the
    // sources' names, which change only when a source is added, removed or renamed: made from the state itself, a fader
    // being dragged would be made again under the mouse (0.15.0-beta.21).
    Timer {
        interval: 200; repeat: true; running: root.visible; triggeredOnStart: true
        onTriggered: {
            // (the demo has a pretend OBS, so the drawing test draws these rows)
            var t = root.mixer.demo ? JSON.stringify({ status: "connected", version: "33.0.3", streaming: true, recording: false, sources: [
                { name: "Mic/Aux", kind: "pulse_input_capture", device: "sluice_stream_mic", muted: false, volume_db: 0, level_db: -14, hear: false },
                { name: "Browser source with a long name from the overlay", kind: "browser_source", device: "", muted: false, volume_db: -6.5, level_db: -22, hear: true },
                { name: "Intro video", kind: "ffmpeg_source", device: "", muted: true, volume_db: -60, level_db: -90, hear: false }] })
                : (root.mixer.obs_state() || "{}")
            if (t === root.obsText) return
            root.obsText = t
            root.obs = JSON.parse(t)
            var names = (root.obs.sources || []).map(function(x) { return x.name })
            if (names.join("\n") !== root.obsNames.join("\n")) root.obsNames = names
        }
    }
    property string obsText: ""
    property var obsNames: []
    function source(name) { return (obs.sources || []).find(function(x) { return x.name === name }) || ({ name: name, device: "", level_db: -90, volume_db: 0 }) }
    // (0.16.0-beta.8: any of Sluice's devices, or OBS's own Desktop Audio and Mic/Aux on Default, which is Sluice: with a
    // source per channel, or as a fresh OBS comes, it said that no source records the stream)
    readonly property bool obsRecordsBroadcast: (obs.sources || []).some(function(x) { return /^(sluice_|default$)/.test(x.device || "") && !x.muted })
    readonly property string broadcastText: stream && stream.mute ? "Stream is muted: your stream hears nothing"
        : obs.status !== "connected" ? "Stream is on. OBS is not connected yet"
        : obsRecordsBroadcast ? "Stream is on, and OBS records it"
        : "Stream is on, but no OBS source records from Sluice"
    title: "On air"
    dialogWidth: 520
    Column {
        spacing: 12
        Row {
            spacing: 10
            Rectangle { width: 12; height: 12; radius: 6; anchors.verticalCenter: parent.verticalCenter; color: root.micMuted || root.micOffStream ? Theme.mute : Theme.live }
            Text { text: root.micMuted ? "Your microphone is muted" : root.micOffStream ? "Your microphone is muted on the stream; voice chats hear you" : "Your microphone is live"; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(14) }
        }
        Row {
            spacing: 10
            Rectangle { width: 12; height: 12; radius: 6; anchors.verticalCenter: parent.verticalCenter; color: root.stream && root.stream.mute ? Theme.mute : Theme.cast }
            // (0.15.0-beta.29: it said OBS records Broadcast even while OBS was not connected, or recorded something else)
            Text { text: root.broadcastText; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(14); wrapMode: Text.WordWrap; width: root.availableWidth - 22 }
        }
        // Hear my stream (0.15.0-beta.24: here, from the Help menu)
        SluiceSwitch {
            id: hearSwitch
            text: "Hear my stream: what your audience hears (Ctrl+H)"
            checked: root.mixer ? root.mixer.hear_broadcast() : false
            onToggled: root.hearChanged(checked)
            Connections { target: root; function onVisibleChanged() { if (root.visible && root.mixer) hearSwitch.checked = root.mixer.hear_broadcast() } }
        }
        Row {
            spacing: 8
            HudButton { text: root.micMuted ? "Unmute mic" : "Mute mic"; tone: root.micMuted ? Theme.mute : Theme.text; checked: root.micMuted; onClicked: root.mixer.set_mic_muted(!root.micMuted) }
        }
        // OBS, when Sluice is connected to it: live or not, and its sound sources (which Sluice device each records)
        Text {
            visible: root.obs.status !== undefined
            width: root.availableWidth; wrapMode: Text.WordWrap
            text: root.obs.status === "connected" ? "OBS " + root.obs.version + (root.obs.streaming ? " · streaming" : "") + (root.obs.recording ? " · recording" : "") : "OBS: " + (root.obs.detail || root.obs.status || "")
            color: root.obs.status === "connected" ? Theme.text : Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        }
        // each sound source in OBS (0.15.0-beta.21: with its fader, its level and "I hear it"):
        // the fader is the level on your stream; "I hear it" is OBS's Monitor and Output
        Repeater {
            model: root.obs.status === "connected" ? root.obsNames : []
            Column {
                id: srcRow
                required property string modelData
                readonly property var src: root.source(modelData)
                readonly property bool ours: (src.device || "").indexOf("sluice_") === 0
                width: root.availableWidth
                spacing: 2
                Row {
                    spacing: 8
                    Text { width: srcRow.width - 90 - 110 - 16; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; color: srcRow.ours ? Theme.text : Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                        text: srcRow.modelData + (srcRow.ours ? "  ·  Sluice" : "") }
                    // its sound right now, on a 60 dB scale
                    Rectangle {
                        width: 90; height: 6; radius: 3; anchors.verticalCenter: parent.verticalCenter; color: Theme.segOff
                        Rectangle { height: parent.height; radius: 3; width: parent.width * Math.max(0, Math.min(1, ((srcRow.src.level_db || -90) + 60) / 60)); color: (srcRow.src.level_db || -90) > -3 ? Theme.mute : Theme.live }
                        Accessible.role: Accessible.Indicator
                        Accessible.name: srcRow.modelData + " level " + Math.round(srcRow.src.level_db || -90) + " dB"
                    }
                    HudButton { text: srcRow.src.muted ? "Muted" : "Mute"; tone: srcRow.src.muted ? Theme.mute : Theme.text; checked: !!srcRow.src.muted; height: 26; onClicked: root.mixer.obs_set_mute(srcRow.modelData, !srcRow.src.muted) }
                }
                Row {
                    spacing: 8
                    Slider {
                        id: fader
                        width: srcRow.width - 60 - 110 - 16; from: -60; to: 6; stepSize: 0.5
                        Binding on value { when: !fader.pressed; value: Math.max(-60, srcRow.src.volume_db || 0); restoreMode: Binding.RestoreNone }
                        onMoved: root.mixer.obs_set_volume(srcRow.modelData, value <= -60 ? -100 : value)
                        Accessible.name: srcRow.modelData + " in OBS: " + Math.round(value) + " dB"
                    }
                    Text { anchors.verticalCenter: parent.verticalCenter; width: 50; text: (fader.value <= -60 ? "-∞" : (fader.value > 0 ? "+" : "") + fader.value.toFixed(1)) + " dB"; color: Theme.dim; font.family: Theme.monoFamily; font.pixelSize: Theme.px(11) }
                    SluiceCheck {
                        visible: !srcRow.ours
                        text: "I hear it"
                        checked: !!srcRow.src.hear
                        onToggled: root.mixer.obs_set_hear(srcRow.modelData, checked)
                    }
                }
            }
        }
        Text {
            visible: root.obs.status === "connected" && root.obsNames.length > 0
            width: root.availableWidth; wrapMode: Text.WordWrap
            text: "Leave the faders of Sluice's devices at 0 dB and mix in Sluice: a fader here lowers what is recorded, not what you hear."
            color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
        }
        Text { text: "Ctrl+M mutes your microphone from anywhere in Sluice."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
    }
    buttons: [HudButton { text: "Done"; checked: true; onClicked: root.close() }]
}
