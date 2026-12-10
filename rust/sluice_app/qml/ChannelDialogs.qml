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
        dialogWidth: 520
        property var installed: []
        property var picked: []
        onVisibleChanged: if (visible && root.mixer) {
            installed = root.mixer.demo ? [
                { name: "Baldur's Gate 3", key: "steam:1086940", kind: "game" }, { name: "Counter-Strike 2", key: "steam:730", kind: "game" },
                { name: "Discord", key: "discord", kind: "app" }, { name: "Firefox Web Browser", key: "firefox", kind: "app" },
                { name: "OBS Studio", key: "obs", kind: "app" }, { name: "Spotify", key: "spotify", kind: "app" },
                { name: "VLC media player", key: "vlc", kind: "app" }] : JSON.parse(root.mixer.installed_apps(true) || "[]")
            picked = []
        }
        function toggle(key) { var p = picked.slice(), i = p.indexOf(key); if (i >= 0) p.splice(i, 1); else p.push(key); picked = p }
        // what can be added: playing now first, then everything installed; not what this channel has; the search and
        // Games only applied
        readonly property var shown: {
            var have = root.channel ? (root.channel.apps || []) : [], q = appField.text.trim().toLowerCase(), out = [], keys = {}
            var playing = root.apps.map(function(a) { return { key: a[0], name: a[1], kind: "app", playing: true } })
            var all = playing.concat(installed)
            for (var i = 0; i < all.length; i++) {
                var a = all[i]
                if (keys[a.key] || have.indexOf(a.key) >= 0) continue
                if (gamesOnly.checked && a.kind !== "game") continue
                if (q && a.name.toLowerCase().indexOf(q) < 0 && a.key.indexOf(q) < 0) continue
                keys[a.key] = true
                out.push(a)
            }
            return out
        }
        function label(key) { var e = installed.find(function(x) { return x.key === key }); return e ? e.name : key }
        Text { text: "Apps on this channel play into it wherever they start. An app belongs to one channel; the rest play on Desktop."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap; width: parent.width }
        Repeater {
            model: root.channel ? (root.channel.apps || []) : []
            Item {
                required property string modelData
                width: appsDialog.availableWidth; height: Math.max(32, appName.implicitHeight)
                Text { id: appName; text: appsDialog.label(modelData); color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); wrapMode: Text.Wrap; anchors.left: parent.left; anchors.right: removeApp.left; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter }
                HudButton { id: removeApp; text: "Remove"; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; onClicked: root.edit("assign_app", [modelData, ""]) }
            }
        }
        // App or game (0.15.0-beta.21, as the Python window had): one list to search, with the apps playing now, everything
        // installed and your Steam games; tick several and add them at once, or add a program by the name you type
        TextField {
            id: appField
            width: appsDialog.availableWidth
            placeholderText: "Search apps and games, or type a program's name"
            Accessible.name: "Search apps and games"
            onTextChanged: appsDialog.picked = []
            onAccepted: if (appsDialog.shown.length === 1) appsDialog.toggle(appsDialog.shown[0].key)
        }
        SluiceCheck { id: gamesOnly; width: appsDialog.availableWidth; text: "Games only" }
        ListView {
            id: appList
            width: appsDialog.availableWidth
            height: Math.min(contentHeight, Math.max(140, root.height - 420))
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            model: appsDialog.shown
            ScrollIndicator.vertical: ScrollIndicator {}
            delegate: SluiceCheck {
                required property var modelData
                width: appList.width - 8
                text: modelData.name + (modelData.playing ? "  ·  playing now" : modelData.kind === "game" ? "  ·  game" : "")
                checked: appsDialog.picked.indexOf(modelData.key) >= 0
                onToggled: appsDialog.toggle(modelData.key)
            }
        }
        Text {
            visible: appsDialog.shown.length === 0
            width: appsDialog.availableWidth; wrapMode: Text.WordWrap
            text: appField.text.trim() ? "Nothing installed is called that." : "Nothing to add."
            color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
        }
        Flow {
            width: appsDialog.availableWidth
            spacing: 8
            HudButton {
                visible: appsDialog.picked.length > 0
                tone: Theme.listen
                text: "Add " + (appsDialog.picked.length === 1 ? "it" : appsDialog.picked.length + " of them") + " to " + (root.channel ? root.channel.label : "")
                onClicked: {
                    for (var i = 0; i < appsDialog.picked.length; i++) root.edit("assign_app", [appsDialog.picked[i], root.channel.id])
                    appsDialog.picked = []; appField.text = ""
                }
            }
            HudButton {
                readonly property string typed: appField.text.trim()
                visible: typed.length > 0 && !appsDialog.shown.some(function(a) { return a.name.toLowerCase() === typed.toLowerCase() || a.key === typed.toLowerCase() })
                width: Math.min(implicitWidth, appsDialog.availableWidth)
                text: "Add “" + typed + "” by name"
                onClicked: { root.edit("assign_app", [typed, root.channel.id]); appField.text = "" }
            }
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
