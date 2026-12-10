// SPDX-License-Identifier: GPL-3.0-or-later
// MIDI controllers (ui_controllers in the Python window): press Learn, move a fader, knob or button on your controller,
// then say what it does. Kept in controls.json beside your settings.
import QtQuick
import QtQuick.Controls
import Sluice

SluiceDialog {
    id: root
    property var mixer: null
    property var channels: []
    property var state: ({})
    title: "Controllers"
    dialogWidth: 560
    Timer { interval: 200; repeat: true; running: root.visible; onTriggered: root.state = JSON.parse(root.mixer.midi_state() || "{}") }
    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
        text: (root.state.inputs || 0) + " MIDI input(s) found." + ((root.state.denied || []).length ? " Some could not be opened (is your user in the “audio” group?)." : "") }
    Repeater {
        model: root.state.bindings || []
        Row {
            required property var modelData
            spacing: 8
            Text { width: 360; text: modelData.source + "  →  " + modelData.action + " " + (modelData.channel || "") + (modelData.mix ? " / " + modelData.mix : ""); color: Theme.text; font.family: Theme.monoFamily; font.pixelSize: Theme.px(12); anchors.verticalCenter: parent.verticalCenter }
            HudButton { text: "Remove"; onClicked: root.mixer.midi_bind(modelData.source, "", "", "", "") }
        }
    }
    Row {
        spacing: 8
        HudButton { text: root.state.learning ? "Move a control…" : "Learn"; tone: Theme.listen; onClicked: root.mixer.midi_learn() }
        Text { visible: !!root.state.learned; anchors.verticalCenter: parent.verticalCenter; color: Theme.live; font.family: Theme.monoFamily; font.pixelSize: Theme.px(12); text: root.state.learned ? "Learned " + root.state.learned.source : "" }
    }
    Row {
        visible: !!root.state.learned
        spacing: 8
        SluiceCombo { id: control; width: 110; model: ["fader", "encoder", "button"]; currentIndex: root.state.learned && root.state.learned.kind !== "cc" ? 2 : 0 }
        SluiceCombo { id: action; width: 130; model: ["level", "mute", "master", "master-mute"] }
        SluiceCombo { id: channel; width: 120; enabled: action.currentIndex < 2; model: root.channels.map(function(c) { return c.id }) }
        SluiceCombo { id: mix; width: 110; model: ["listen", "broadcast"] }
        HudButton {
            text: "Keep"
            tone: Theme.listen
            onClicked: root.mixer.midi_bind(root.state.learned.source, control.currentText, action.currentText, action.currentIndex < 2 ? channel.currentText : "", mix.currentText)
        }
    }
    buttons: [HudButton { text: "Done"; onClicked: root.close() }]
}
