// SPDX-License-Identifier: GPL-3.0-or-later
// On Air (ui_popover in the Python window): what your stream gets right now, at a glance, and the two mutes that matter
// while live: your microphone, and the whole Broadcast.
import QtQuick
import Sluice

SluiceDialog {
    id: root
    property var mixer: null
    property var settings: ({})
    property var live: ({})
    readonly property var stream: (settings.mixes || []).find(function(m) { return m.id === "stream" }) || null
    readonly property bool micMuted: !!live.mic_muted
    property var obs: ({})
    Timer { interval: 500; repeat: true; running: root.visible; triggeredOnStart: true; onTriggered: { var t = root.mixer.obs_state() || "{}"; if (t !== root.obsText) { root.obsText = t; root.obs = JSON.parse(t) } } }
    property string obsText: ""   // (kept until OBS's state changes: its mute buttons were made again twice a second, 0.15.0-beta.20)
    title: "On air"
    dialogWidth: 420
    Column {
        spacing: 12
        Row {
            spacing: 10
            Rectangle { width: 12; height: 12; radius: 6; anchors.verticalCenter: parent.verticalCenter; color: root.micMuted ? Theme.mute : Theme.live }
            Text { text: root.micMuted ? "Your microphone is muted" : "Your microphone is live"; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(14) }
        }
        Row {
            spacing: 10
            Rectangle { width: 12; height: 12; radius: 6; anchors.verticalCenter: parent.verticalCenter; color: root.stream && root.stream.mute ? Theme.mute : Theme.cast }
            Text { text: root.stream && root.stream.mute ? "Broadcast is muted: your stream hears nothing" : "Broadcast is on: OBS records “Sluice: Broadcast”"; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(14); wrapMode: Text.WordWrap; width: 320 }
        }
        Row {
            spacing: 8
            HudButton { text: root.micMuted ? "Unmute mic" : "Mute mic"; tone: Theme.mute; checked: root.micMuted; onClicked: root.mixer.set_mic_muted(!root.micMuted) }
            HudButton { text: root.stream && root.stream.mute ? "Unmute Broadcast" : "Mute Broadcast"; tone: Theme.mute; checked: !!(root.stream && root.stream.mute); onClicked: root.mixer.set_mix_mute("stream", !(root.stream && root.stream.mute)) }
        }
        // OBS, when Sluice is connected to it: live or not, and its sound sources (which Sluice device each records)
        Text {
            visible: root.obs.status !== undefined
            width: 370; wrapMode: Text.WordWrap
            text: root.obs.status === "connected" ? "OBS " + root.obs.version + (root.obs.streaming ? " · streaming" : "") + (root.obs.recording ? " · recording" : "") : "OBS: " + (root.obs.detail || root.obs.status || "")
            color: root.obs.status === "connected" ? Theme.text : Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        }
        Repeater {
            model: root.obs.status === "connected" ? (root.obs.sources || []) : []
            Row {
                required property var modelData
                spacing: 8
                Text { width: 250; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; color: modelData.device.indexOf("sluice_") === 0 ? Theme.text : Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                    text: modelData.name + (modelData.device.indexOf("sluice_") === 0 ? "  ·  Sluice" : "") }
                HudButton { text: modelData.muted ? "Muted" : "Mute"; tone: Theme.mute; checked: modelData.muted; height: 26; onClicked: root.mixer.obs_set_mute(modelData.name, !modelData.muted) }
            }
        }
        Text { text: "Ctrl+M mutes your microphone from anywhere in Sluice."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
    }
}
