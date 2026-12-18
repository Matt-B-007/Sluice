// SPDX-License-Identifier: GPL-3.0-or-later
// Output (0.16.0-beta.1): where the two mixes go, on one circle like the channels: the outer ring is You (your headphones),
// the inner ring Stream (what OBS gets). Under it: your headphones and their mute; Stream, its mute and Hear my stream.
// (Until 0.15 these were two cards, Headphones and Stream.)
import QtQuick
import Sluice

Card {
    id: root
    property var you: ({})          // the "monitor" mix
    property var stream: ({})       // the "stream" mix
    property var mixer: null
    property var sinks: []
    property real youLive: 0
    property real streamLive: 0
    property bool hearing: false
    property bool obsConnected: false
    property bool compact: false
    signal hearToggled()
    index: "→"
    title: "Output"
    readonly property real s: width / 192
    pad: Math.round(16 * s)
    LevelDial {
        id: dial
        objectName: "dial-output"
        width: 2 * (78 * root.s + 7); height: width
        x: root.width / 2 - width / 2
        y: 132 * root.s - height / 2
        thickness: 14 * root.s
        ringGap: 6 * root.s
        numberSize: 30 * root.s
        showDb: false
        youDb: root.you.gain_db || 0
        streamDb: root.stream.gain_db || 0
        youMuted: !!root.you.mute
        streamMuted: !!root.stream.mute
        youLive: root.youLive
        streamLive: root.streamLive
        caption: "Output"
        mixer: root.mixer
        onMoved: function(which, db) { if (root.mixer) root.mixer.edit("set_master", JSON.stringify([which, db])) }
    }
    Text {
        anchors.horizontalCenter: parent.horizontalCenter
        y: dial.y + dial.height / 2 + 78 * root.s + 12
        text: dial.streamMuted ? "Stream muted" : "Stream " + Theme.pctNumber(dial.shownStream) + "%"   // (0.16.0-beta.4: named)
        color: dial.streamMuted ? Theme.red : Theme.stream
        font.family: Theme.monoFamily; font.pixelSize: Theme.px(10)
    }
    Column {
        x: root.pad
        y: dial.y + dial.height + 34 * root.s
        width: root.width - 2 * root.pad
        spacing: 0
        Repeater {
            model: ["monitor", "stream"]
            Item {
                required property string modelData
                readonly property bool isYou: modelData === "monitor"
                readonly property var mix: isYou ? root.you : root.stream
                width: parent.width
                height: root.compact ? 96 : 124
                Rectangle { width: parent.width; height: 1; color: Theme.line }
                Text { y: 14; text: parent.isYou ? "YOU" : "STREAM"; color: parent.isYou ? Theme.you : Theme.stream; font.family: Theme.textFamily; font.pixelSize: Theme.px(11); font.letterSpacing: 2.6 }
                Column {
                    anchors.right: parent.right; y: 14
                    Text { anchors.right: parent.right; text: parent.parent.mix.mute ? "muted" : Theme.levelText(parent.parent.mix.gain_db || 0); color: parent.parent.mix.mute ? Theme.red : (parent.parent.isYou ? Theme.you : Theme.stream); font.family: Theme.monoFamily; font.pixelSize: Theme.px(10) }
                    Text { anchors.right: parent.right; text: Theme.dbText(parent.parent.mix.gain_db || 0); color: Theme.dim; font.family: Theme.monoFamily; font.pixelSize: Theme.px(9.5) }
                }
                SluiceCombo {
                    visible: parent.isYou
                    y: 40; width: parent.width; height: 24
                    model: [["", "Your default output"]].concat(root.sinks)
                    textRole: "1"
                    displayText: currentIndex >= 0 && model[currentIndex] ? model[currentIndex][1] : (root.you.device || "Your default output")
                    selected: { for (var i = 0; i < model.length; i++) if (model[i][0] === (root.you.device || "")) return i; return -1 }
                    onActivated: function(i) { if (root.mixer) root.mixer.edit("set_mix_device", JSON.stringify(["monitor", model[i][0]])) }
                    Accessible.name: "Your headphones"
                }
                Text {
                    visible: !parent.isYou
                    y: 44; width: parent.width; elide: Text.ElideRight
                    text: "to OBS · " + (root.obsConnected ? "connected" : "waiting for OBS")
                    color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
                }
                Row {
                    y: root.compact ? 68 : 76
                    spacing: 8
                    HudButton {
                        width: 56; height: 24
                        text: parent.parent.mix.mute ? "Muted" : "Mute"
                        tone: parent.parent.mix.mute ? Theme.red : Theme.text
                        checked: !!parent.parent.mix.mute
                        onClicked: if (root.mixer) root.mixer.set_mix_mute(parent.parent.modelData, !parent.parent.mix.mute)
                        Accessible.name: (parent.parent.isYou ? "Your headphones" : "Stream") + (parent.parent.mix.mute ? ": unmute" : ": mute")
                    }
                    HudButton {
                        visible: !parent.parent.isYou
                        width: Math.min(110, parent.parent.width - 64); height: 24
                        // (0.16.0-beta.2: the short words whenever the long ones do not fit; it showed "Hear my stre…")
                        text: root.compact || width < 108 ? "Hear it" : "Hear my stream"
                        checked: root.hearing
                        onClicked: root.hearToggled()
                        Accessible.name: "Hear my stream in your headphones"
                    }
                }
            }
        }
    }
}
