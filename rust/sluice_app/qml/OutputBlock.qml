// SPDX-License-Identifier: GPL-3.0-or-later
// Where a mix goes (Headphones for Listen, Stream for Broadcast): its dial and its mute.
import QtQuick
import QtQuick.Controls as Controls  // (as Controls: its Dial would hide Sluice's)
import Sluice

Panel {
    id: root
    required property var mix
    property real live: 0
    property var mixer: null
    property var sinks: []
    property string title: mix.id === "monitor" ? "Headphones" : "Stream"
    property string note: mix.id === "monitor" ? "Listen mix" : "Broadcast mix"
    tone: Theme.mixColor(mix.id)
    padding: 14
    implicitHeight: root.mix.id === "monitor" ? 268 : 230
    Row {
        id: head
        width: parent.width
        Text { text: Theme.cased(root.title); color: Theme.text; font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily; font.pixelSize: Theme.px(15); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2; width: parent.width - noteText.width }
        Text { id: noteText; text: Theme.cased(root.note); color: Theme.mixTextColor(root.mix.id); font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(10); anchors.verticalCenter: parent.verticalCenter }
    }
    Controls.ComboBox {
        id: device
        visible: root.mix.id === "monitor"
        anchors.top: head.bottom; anchors.topMargin: 8
        width: parent.width; height: visible ? 30 : 0
        model: [["", "Your default output"]].concat(root.sinks)
        textRole: "1"
        displayText: currentIndex >= 0 && model[currentIndex] ? model[currentIndex][1] : (root.mix.device || "Your default output")
        currentIndex: { for (var i = 0; i < model.length; i++) if (model[i][0] === (root.mix.device || "")) return i; return -1 }
        delegate: Controls.ItemDelegate { required property var modelData; required property int index; text: modelData[1]; width: device.width; highlighted: device.highlightedIndex === index }
        onActivated: function(i) { if (root.mixer) root.mixer.edit("set_mix_device", JSON.stringify(["monitor", model[i][0]])) }
        Accessible.name: "Headphones device"
    }
    Dial {
        id: dial
        anchors.top: device.visible ? device.bottom : head.bottom; anchors.topMargin: 10
        anchors.horizontalCenter: parent.horizontalCenter
        width: 112; height: 112
        db: root.mix.gain_db || 0
        live: root.live
        color: Theme.mixColor(root.mix.id)
        muted: !!root.mix.mute
        caption: Theme.mixName(root.mix.id)
        onMoved: function(db) { if (root.mixer) root.mixer.edit("set_master", JSON.stringify([root.mix.id, db])) }
    }
    HudButton {
        anchors.top: dial.bottom; anchors.topMargin: 12
        width: parent.width
        text: root.mix.mute ? "Muted" : "Mute"
        tone: Theme.mixColor(root.mix.id)
        checked: !!root.mix.mute
        onClicked: if (root.mixer) root.mixer.set_mix_mute(root.mix.id, !root.mix.mute)
    }
}
