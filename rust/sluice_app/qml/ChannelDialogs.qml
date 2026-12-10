// SPDX-License-Identifier: GPL-3.0-or-later
// The dialogs a channel's "•••" menu opens: rename it, its colour, its inputs, its apps, removing it. And adding a channel.
import QtQuick
import QtQuick.Controls
import Sluice

Item {
    id: root
    property var mixer: null
    property var live: ({})       // the engine's lists: sinks, sources, apps
    property var apps: []         // what plays now, kept until it changes (Main.qml)
    property var sources: []      // your inputs and outputs' "What … plays", kept until they change (Main.qml)
    readonly property var inputs: sources.filter(function(s) { return s[0].slice(-8) !== ".monitor" })
    readonly property var monitors: sources.filter(function(s) { return s[0].slice(-8) === ".monitor" })
    property var channels: []
    property var channel: null
    function edit(op, args) { if (mixer) return mixer.edit(op, JSON.stringify(args)); return "" }
    function openRename(c) { channel = c; nameField.text = c.label; renameDialog.open(); nameField.forceActiveFocus(); nameField.selectAll() }
    function openAdd() { channel = null; nameField.text = ""; renameDialog.open(); nameField.forceActiveFocus() }
    function openInputs(c) { channel = c; inputsDialog.open() }
    function openApps(c) { channel = c; appField.text = ""; appsDialog.open() }
    function openRemove(c) { channel = c; removeDialog.open() }
    function openColour(c) { channel = c; colourDialog.open() }
    readonly property var colours: ["#2dd4bf", "#3ddc84", "#ff9f43", "#b78cff", "#a3e635", "#f5c542", "#e879f9", "#8aa0b8"]

    SluiceDialog {
        id: renameDialog
        title: root.channel ? "Rename " + root.channel.label : "Add a channel"
        dialogWidth: 420
        Text { text: root.channel ? "The name shows on the card and in OBS (“Sluice: " + (nameField.text || "…") + "”)." : "Name it for what plays in it: Game, Chat, Music…"; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap; width: parent.width }
        TextField {
            id: nameField
            width: parent.width
            maximumLength: 24
            placeholderText: "Channel name"
            Accessible.name: "Channel name"
            onAccepted: okButton.clicked()
        }
        buttons: [
            HudButton { text: "Cancel"; onClicked: renameDialog.close() },
            HudButton {
                id: okButton
                text: root.channel ? "Rename" : "Add"
                tone: Theme.listen
                enabled: nameField.text.trim().length > 0
                onClicked: {
                    if (root.channel) root.edit("rename_channel", [root.channel.id, nameField.text])
                    else root.edit("add_channel", [nameField.text])
                    renameDialog.close()
                }
            }
        ]
    }
    SluiceDialog {
        id: colourDialog
        title: "Colour"
        Row {
            spacing: 10
            Repeater {
                model: root.colours
                Rectangle {
                    required property string modelData
                    width: 34; height: 34; radius: Theme.clean ? 17 : 3
                    color: modelData
                    border.color: root.channel && root.channel.color === modelData ? Theme.text : "transparent"
                    border.width: 2
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Button
                    Accessible.name: "Colour " + modelData
                    Keys.onSpacePressed: { root.edit("set_channel_color", [root.channel.id, modelData]); colourDialog.close() }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: { root.edit("set_channel_color", [root.channel.id, modelData]); colourDialog.close() } }
                }
            }
        }
        buttons: [HudButton { text: "Close"; onClicked: colourDialog.close() }]
    }
    SluiceDialog {
        id: inputsDialog
        title: root.channel ? root.channel.label + ": inputs" : "Inputs"
        dialogWidth: 480
        Text { text: "Microphones and other inputs that play into this channel. “What … plays” is the sound of one of your outputs."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap; width: parent.width }
        // (0.15.0-beta.20: the names wrap inside the dialog instead of running past its edge, and your microphones come
        // first, then what your outputs play)
        Column {
            width: parent.width
            spacing: 4
            SluiceCheck {
                width: parent.width
                text: "Your default microphone"
                checked: root.channel ? (root.channel.devices || []).indexOf("") >= 0 : false
                onToggled: root.toggleDevice("", checked)
            }
            Text { visible: root.inputs.length > 0; topPadding: 8; text: Theme.cased("Microphones and inputs"); color: Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(11); font.weight: Font.DemiBold }
            Repeater {
                model: root.inputs
                SluiceCheck {
                    required property var modelData
                    width: parent.width
                    text: modelData[1]
                    checked: root.channel ? (root.channel.devices || []).indexOf(modelData[0]) >= 0 : false
                    onToggled: root.toggleDevice(modelData[0], checked)
                }
            }
            Text { visible: root.monitors.length > 0; topPadding: 8; text: Theme.cased("What your outputs play"); color: Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(11); font.weight: Font.DemiBold }
            Repeater {
                model: root.monitors
                SluiceCheck {
                    required property var modelData
                    width: parent.width
                    text: modelData[1]
                    checked: root.channel ? (root.channel.devices || []).indexOf(modelData[0]) >= 0 : false
                    onToggled: root.toggleDevice(modelData[0], checked)
                }
            }
            Text { visible: !root.sources.length; text: "The list fills in once Sluice's audio is running."; color: Theme.faint; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); width: parent.width; wrapMode: Text.WordWrap }
        }
        buttons: [HudButton { text: "Done"; onClicked: inputsDialog.close() }]
    }
    function toggleDevice(name, on) {
        var list = (channel.devices || []).slice()
        var at = list.indexOf(name)
        if (on && at < 0) list.push(name)
        if (!on && at >= 0) list.splice(at, 1)
        edit("set_devices", [channel.id, list])
    }
    SluiceDialog {
        id: appsDialog
        title: root.channel ? root.channel.label + ": apps" : "Apps"
        dialogWidth: 480
        Text { text: "Apps on this channel play into it wherever they start. An app belongs to one channel; the rest play on Desktop."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap; width: parent.width }
        Repeater {
            model: root.channel ? (root.channel.apps || []) : []
            Item {
                required property string modelData
                width: appsDialog.availableWidth; height: Math.max(32, appName.implicitHeight)
                Text { id: appName; text: modelData; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); wrapMode: Text.Wrap; anchors.left: parent.left; anchors.right: removeApp.left; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter }
                HudButton { id: removeApp; text: "Remove"; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; onClicked: root.edit("assign_app", [modelData, ""]) }
            }
        }
        Text { text: "Playing now"; color: Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); visible: root.apps.length > 0 }
        Flow {
            width: parent.width
            spacing: 6
            Repeater {
                model: root.apps
                HudButton {
                    required property var modelData
                    width: Math.min(implicitWidth, appsDialog.availableWidth)
                    visible: root.channel && (root.channel.apps || []).indexOf(modelData[0]) < 0
                    text: "+ " + modelData[1]
                    onClicked: root.edit("assign_app", [modelData[0], root.channel.id])
                }
            }
        }
        Row {
            spacing: 8
            TextField { id: appField; width: appsDialog.availableWidth - addApp.width - 8; placeholderText: "Or type a program's name (chrome, discord…)"; Accessible.name: "Program name"; onAccepted: addApp.clicked() }
            HudButton { id: addApp; text: "Add"; tone: Theme.listen; enabled: appField.text.trim().length > 0; onClicked: { root.edit("assign_app", [appField.text, root.channel.id]); appField.text = "" } }
        }
        buttons: [HudButton { text: "Done"; onClicked: appsDialog.close() }]
    }
    SluiceDialog {
        id: removeDialog
        title: root.channel ? "Remove " + root.channel.label + "?" : "Remove"
        dialogWidth: 420
        Text { text: "Its apps go back to Desktop, and “Sluice: " + (root.channel ? root.channel.label : "") + "” disappears from OBS."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap; width: parent.width }
        buttons: [
            HudButton { text: "Cancel"; onClicked: removeDialog.close() },
            HudButton { text: "Remove"; tone: Theme.mute; onClicked: { root.edit("remove_channel", [root.channel.id]); removeDialog.close() } }
        ]
    }
}
