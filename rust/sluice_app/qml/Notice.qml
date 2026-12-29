// SPDX-License-Identifier: GPL-3.0-or-later
// A message over the window (0.16.0-beta.10; a strip until then): what Sluice did by itself, with Undo; what needs a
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
    property var about: []          // the app a message is about and the channel its button puts it on (0.16.0-beta.15)
    property var removed: null       // the channel that Undo brings back, and its place (0.16.0-beta.17)
    property string until: ""       // what it is about: it goes once that is right again (0.16.0-beta.16)
    property var undo: []           // Tune my mic: the effects as they were
    signal acted()
    signal chose(string channel)
    signal later()                  // a new app's question put off, or not answered in time
    function show(words, act, who, extra, guessed, look) {
        var parts = words.split("\n")
        text = parts[0]; sub = parts[1] || ""; action = act; app = who || ""
        choices = act === "" && who ? (extra || []) : []
        undo = act === "Undo" && !who ? (extra || []) : []
        guess = guessed || ""; about = []; until = ""; removed = null
        icon = (look || [])[0] || "sparkles"; ink = (look || [])[1] || Theme.text
        visible = true; timer.restart()
    }
    visible: false
    // (0.16.0-beta.16) in a row of its own above the mixer, so as low as it can be: a question's answers stand beside it
    property real room: parent ? parent.width : 420
    readonly property bool beside: choices.length > 0 && room >= 820
    width: Math.min(choices.length ? (beside ? 1080 : 560) : Math.max(420, Math.min(640, Math.max(first.implicitWidth, second.implicitWidth) + 100 + (button.visible ? button.width : 0))), room - 24)
    height: Math.max(body.height, beside ? answers.height : 0) + 26
    radius: 14; color: Theme.sheet; border.color: Theme.edge
    Accessible.role: Accessible.AlertMessage
    Accessible.name: text + " " + sub
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons }
    Icon { visible: !root.choices.length; x: 16; y: 17; name: root.icon; size: 18; color: root.ink }
    Column {
        id: body
        x: root.choices.length ? 18 : 46; y: root.beside ? (root.height - height) / 2 : 13
        width: root.beside ? Math.min(300, Math.max(first.implicitWidth, second.implicitWidth) + 2) : root.width - x - (root.choices.length ? 18 : (button.visible ? button.width + 10 : 0) + 38)
        Words { id: first; width: parent.width - (root.choices.length && !root.beside ? 24 : 0); wrapMode: Text.WordWrap; text: root.text; weight: root.choices.length ? 2 : 0 }
        Words { id: second; visible: root.sub !== ""; width: parent.width; wrapMode: Text.WordWrap; text: root.sub; size: 12; color: Theme.dim }
        Item { visible: root.choices.length > 0 && !root.beside; width: 1; height: 12 }
        Item { id: under; visible: root.choices.length > 0 && !root.beside; width: parent.width; height: answers.height }
    }
    Item {
        id: place
        x: root.beside ? body.x + body.width + 22 : body.x; y: root.beside ? (root.height - answers.height) / 2 : body.y + under.y
        width: root.beside ? root.width - x - 46 : body.width; height: answers.height
        visible: root.choices.length > 0
        Flow {
            id: answers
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
