// SPDX-License-Identifier: GPL-3.0-or-later
// The side panel of Output (0.16.0-beta.10): everything, mixed: what goes to your headphones, and what goes to OBS.
import QtQuick
import Sluice

Column {
    id: root
    property var win: null
    spacing: 0
    component Part: Item {
        id: part
        property string which: "monitor"
        property string icon: ""
        property string sub: ""
        readonly property bool isStream: which === "stream"
        readonly property bool off: { root.win.settings; return !!root.win.mixById(which).mute }
        width: root.width; height: Theme.px(40) + 38
        Icon { y: 9; name: part.icon; size: 18; color: part.isStream ? Theme.streamText : Theme.text }
        Column { x: Theme.px(28); Words { text: part.isStream ? "Stream" : "You"; weight: 2 } Words { text: part.sub; size: 12; color: Theme.dim } }
        HudButton {
            anchors.right: parent.right; y: 3; width: Theme.px(92); height: Theme.px(28)
            objectName: "output-mute-" + part.which
            icon: part.off ? "volume-x" : "volume-2"; text: part.off ? "Muted" : "Mute"; tone: part.off && part.isStream ? Theme.stream : Theme.text
            checkable: true; checked: part.off
            onClicked: root.win.setMuted("output", part.which, !part.off)
            Accessible.name: (part.isStream ? "Everything on your stream: " : "Everything in your headphones: ") + (part.off ? "unmute" : "mute")
        }
        Fader { id: slider; y: Theme.px(40) + 6; width: parent.width - 62; upright: false; win: root.win; channel: "output"; which: part.which; muted: part.off; live: root.win.liveOf("output", part.which); caption: "Output"; objectName: "panel-output-" + part.which; onTypeAsked: number.type() }
        LevelNumber { id: number; anchors.right: parent.right; y: slider.y - 2; height: 24; win: root.win; channel: "output"; which: part.which; muted: part.off; size: 17; percent: true; caption: "Output" }
    }
    Item { width: 1; height: 18 }
    Part { which: "monitor"; icon: "headphones"; sub: "What you hear" }
    Words { topPadding: 6; bottomPadding: 8; text: "My headphones"; size: 12; weight: 1; color: Theme.dim }
    DevicePick { width: root.width; win: root.win; kind: "output" }
    Item { width: 1; height: 20 }
    Rectangle { width: root.width; height: 1; color: "#14ffffff" }
    Item { width: 1; height: 20 }
    Part { which: "stream"; icon: "radio"; sub: root.win.obs.status === "connected" ? "OBS connected" : "Waiting for OBS" }
    Rectangle { width: root.width; height: 1; color: "#14ffffff" }
    Item {
        width: root.width; height: Math.max(58, hearWords.implicitHeight + 20)
        Column {
            id: hearWords
            anchors.verticalCenter: parent.verticalCenter; width: parent.width - 56
            Words { text: "Hear my stream" }
            Words { width: parent.width; wrapMode: Text.WordWrap; text: "Play what your viewers get in my headphones"; size: 12; color: Theme.dim }
        }
        SluiceSwitch { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; checked: root.win.hearing; onToggled: { root.win.toggleHear(); checked = Qt.binding(function() { return root.win.hearing }) } Accessible.name: "Hear my stream" }
    }
}
