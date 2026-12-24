// SPDX-License-Identifier: GPL-3.0-or-later
// A message over the window, bottom right (0.16.0-beta.10; a strip until then): what Sluice did by itself, with Undo; what needs a
// look; talking while muted; a new app: which channel? Each is said once and goes after half a minute, or with ✕.
import QtQuick
import Sluice

Rectangle {
    id: root
    property var win: null
    property string text: ""
    property string sub: ""
    property string icon: ""
    property color ink: Theme.text
    property string action: ""
    property string app: ""
    property var choices: []        // a new app: [[channel id, label], …]
    property string guess: ""
    property var undo: []           // Tune my mic: the effects as they were
    signal acted()
    signal chose(string channel)
    signal later()                  // a new app's question put off, or not answered in time
    function show(words, act, who, extra, guessed, look) {
        var parts = words.split("\n")
        text = parts[0]; sub = parts[1] || ""; action = act; app = who || ""
        choices = act === "" && who ? (extra || []) : []
        undo = act === "Undo" && !who ? (extra || []) : []
        guess = guessed || ""
        icon = (look || [])[0] || "sparkles"; ink = (look || [])[1] || Theme.text
        visible = true; timer.restart()
    }
    visible: false
    width: Math.min(choices.length ? 372 : 420, parent ? parent.width - 24 : 420)
    height: body.height + 30
    radius: 14; color: Theme.sheet; border.color: Theme.edge
    Accessible.role: Accessible.AlertMessage
    Accessible.name: text + " " + sub
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
    Icon { visible: !root.choices.length; x: 16; y: 17; name: root.icon; size: 18; color: root.ink }
    Column {
        id: body
        x: root.choices.length ? 18 : 46; y: 15
        width: root.width - x - (root.choices.length ? 18 : (button.visible ? button.width + 10 : 0) + 38)
        Words { width: parent.width - (root.choices.length ? 24 : 0); wrapMode: Text.WordWrap; text: root.text; weight: root.choices.length ? 2 : 0 }
        Words { visible: root.sub !== ""; width: parent.width; wrapMode: Text.WordWrap; text: root.sub; size: 12; color: Theme.dim }
        Item { visible: root.choices.length > 0; width: 1; height: 12 }
        Flow {
            visible: root.choices.length > 0
            width: parent.width; spacing: 7
            Repeater {
                model: root.choices
                HudButton { required property var modelData; height: Theme.px(28); text: modelData[1]; checked: modelData[0] === root.guess; onClicked: root.chose(modelData[0]) }
            }
            HudButton { height: Theme.px(28); text: "Leave it"; onClicked: root.chose(""); Accessible.name: "Leave it on Desktop" }
            HudButton { flat: true; height: Theme.px(28); text: "Ask later"; onClicked: root.later() }
        }
    }
    HudButton {
        id: button
        visible: root.action !== "" && !root.choices.length
        anchors.right: close.left; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter
        height: Theme.px(28); text: root.action
        onClicked: root.acted()
    }
    HudButton {
        id: close
        flat: true; icon: "x"; width: 28; height: 28
        anchors.right: parent.right; anchors.rightMargin: 8; y: 10
        // (✕ on a new app's question: it stays on Desktop, and is not asked again)
        onClicked: { if (root.choices.length) root.chose(""); else root.visible = false }
        Accessible.name: "Close the message"
    }
    // (a new app's question not answered in time is asked again in ten minutes: 0.16.0-beta.2)
    Timer { id: timer; interval: 30000; onTriggered: { if (root.choices.length) root.later(); else root.visible = false } }
}
