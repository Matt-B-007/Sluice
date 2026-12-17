// SPDX-License-Identifier: GPL-3.0-or-later
// The dialogs a channel's ⋯ menu opens (0.15.0-beta.29: three): Name and colour, What plays here (its apps, and its inputs),
// and removing it. And adding a channel.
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
    // (0.15.0-beta.29) the channel a dialog is for, looked up by its id each time the settings change: a copy kept from
    // when the dialog opened did not change, so Add and Remove in the apps dialog seemed to do nothing until it reopened
    property string channelId: ""
    readonly property var channel: channelId === "" ? null : (channels.find(function(c) { return c.id === channelId }) || null)
    function edit(op, args) { if (mixer) return mixer.edit(op, JSON.stringify(args)); return "" }
    function openRename(c) { channelId = c.id; nameField.text = c.label; renameDialog.open(); nameField.forceActiveFocus(); nameField.selectAll() }
    function openAdd() { channelId = ""; nameField.text = ""; renameDialog.open(); nameField.forceActiveFocus() }
    function openInputs(c) { channelId = c.id; appsDialog.close(); inputsDialog.open() }
    function openApps(c) { channelId = c.id; inputsDialog.close(); appField.text = ""; appsDialog.open() }
    // What plays here: a channel with inputs (the Mic), and Desktop, start with the inputs; the others with their apps
    function openWhat(c) { if (c.id === "desktop" || (c.devices || []).length > 0) openInputs(c); else openApps(c) }
    function openRemove(c) { channelId = c.id; removeDialog.open() }
    readonly property var colours: ["#2dd4bf", "#3ddc84", "#ff9f43", "#b78cff", "#a3e635", "#f5c542", "#e879f9", "#8aa0b8"]

    SluiceDialog {
        id: renameDialog
        title: root.channel ? "Name and colour" : "Add a channel"
        dialogWidth: 420
        Text { text: root.channel ? "The name shows on the card and in OBS (“Sluice: " + (nameField.text || "…") + "”)." : "Name it for what plays in it: Game, Chat, Music…"; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap; width: parent.width }
        TextField {
            id: nameField
            width: parent.width
            maximumLength: 24
            placeholderText: "Channel name"
            Accessible.name: "Channel name"
            onAccepted: if (okButton.enabled) okButton.clicked()
        }
        // (0.15.0-beta.29: an empty name said nothing; the button was only greyed)
        Text { visible: nameField.text.trim().length === 0; text: "Type a name to go on."; color: Theme.warn; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
        // the colour, in the same dialog (0.15.0-beta.29: it was a dialog of its own)
        Row {
            visible: root.channel !== null
            spacing: 10
            Repeater {
                model: root.colours
                Rectangle {
                    required property string modelData
                    readonly property bool chosen: root.channel !== null && root.channel.color === modelData
                    width: 30; height: 30; radius: Theme.clean ? 15 : 3
                    color: modelData
                    border.color: chosen ? Theme.text : "transparent"
                    border.width: 2
                    activeFocusOnTab: true
                    Accessible.role: Accessible.RadioButton
                    Accessible.name: "Colour " + modelData
                    Accessible.checked: chosen
                    Keys.onSpacePressed: root.edit("set_channel_color", [root.channel.id, modelData])
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.edit("set_channel_color", [root.channel.id, modelData]) }
                }
            }
        }
        buttons: [
            HudButton { text: "Cancel"; onClicked: renameDialog.close() },
            HudButton {
                id: okButton
                text: root.channel ? "Done" : "Add"
                tone: Theme.listen
                enabled: nameField.text.trim().length > 0
                onClicked: {
                    if (root.channel) { if (nameField.text.trim() !== root.channel.label) root.edit("rename_channel", [root.channel.id, nameField.text]) }
                    else root.edit("add_channel", [nameField.text])
                    renameDialog.close()
                }
            }
        ]
    }
    SluiceDialog {
        id: inputsDialog
        title: root.channel ? "What plays in " + root.channel.label : "Inputs"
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
        buttons: [
            HudButton { visible: root.channel !== null && root.channel.id !== "desktop"; text: "Apps and games…"; onClicked: root.openApps(root.channel) },
            HudButton { text: "Done"; tone: Theme.listen; checked: true; onClicked: inputsDialog.close() }
        ]
    }
    function toggleDevice(name, on) {
        var list = (channel.devices || []).slice()
        var at = list.indexOf(name)
        if (on && at < 0) list.push(name)
        if (!on && at >= 0) list.splice(at, 1)
        edit("set_devices", [channel.id, list])
    }
    // A channel's apps (0.15.0-beta.24): a search, filters (All, Playing now, Games, Installed), then sections (On this
    // channel, Playing now, Games, Apps), each app with its picture letter, where it plays now and one button: Add, or
    // Move here when it is on another channel. A Steam game Sluice has no name for is "A Steam game", never its number.
    SluiceDialog {
        id: appsDialog
        title: root.channel ? "What plays in " + root.channel.label : "Apps"
        dialogWidth: 560
        property var installed: []
        property string filter: "all"
        onVisibleChanged: if (visible && root.mixer) {
            installed = root.mixer.demo ? [
                { name: "Baldur's Gate 3", key: "steam:1086940", kind: "game" }, { name: "Counter-Strike 2", key: "steam:730", kind: "game" },
                { name: "Discord", key: "discord", kind: "app" }, { name: "Firefox Web Browser", key: "firefox", kind: "app" },
                { name: "OBS Studio", key: "obs", kind: "app" }, { name: "Spotify", key: "spotify", kind: "app" },
                { name: "VLC media player", key: "vlc", kind: "app" }] : JSON.parse(root.mixer.installed_apps(true) || "[]")
            filter = "all"
        }
        function label(key) {
            var e = installed.find(function(x) { return x.key === key }) || root.apps.map(function(a) { return { key: a[0], name: a[1] } }).find(function(x) { return x.key === key })
            if (e && e.name && e.name.indexOf("steam:") !== 0) return e.name.replace(/\s*[—–-]\s*steam_app_\d+/, "")
            return key.indexOf("steam:") === 0 ? "A Steam game" : key
        }
        // the channel an app plays on now (another one than this), or ""
        function where(key) {
            var c = root.channels.find(function(c) { return c !== null && root.channel && c.id !== root.channel.id && (c.apps || []).indexOf(key) >= 0 })
            return c ? c.label : ""
        }
        readonly property var mine: root.channel ? (root.channel.apps || []) : []
        // the sections: [title, mark, list]
        readonly property var sections: {
            var q = appField.text.trim().toLowerCase(), keys = {}, playing = [], games = [], apps = []
            for (var m = 0; m < mine.length; m++) keys[mine[m]] = true
            function fits(a) { return !q || label(a.key).toLowerCase().indexOf(q) >= 0 || a.key.toLowerCase().indexOf(q) >= 0 }
            root.apps.forEach(function(a) {
                // (a Steam game playing now: its name without Steam's number, and not listed again under Games)
                var steam = /steam_app_(\d+)/.exec(a[0] + " " + a[1])
                var known = steam ? installed.find(function(x) { return x.key === "steam:" + steam[1] }) : null
                var e = { key: a[0], name: known ? known.name : a[1].replace(/\s*[—–-]\s*steam_app_\d+/, ""), kind: steam ? "game" : "app", playing: true }
                if (steam) keys["steam:" + steam[1]] = true
                if (!keys[e.key] && fits(e)) { keys[e.key] = true; playing.push(e) }
            })
            installed.forEach(function(a) {
                if (keys[a.key] || !fits(a)) return
                keys[a.key] = true
                ;(a.kind === "game" ? games : apps).push(a)
            })
            var out = []
            var have = mine.filter(function(k) { return !q || label(k).toLowerCase().indexOf(q) >= 0 }).map(function(k) { return { key: k, name: label(k), here: true } })
            if (filter === "all" && have.length) out.push(["On " + (root.channel ? root.channel.label : "this channel"), "●", have])
            if ((filter === "all" || filter === "playing") && playing.length) out.push(["Playing now", "▶", playing])
            if ((filter === "all" || filter === "games" || filter === "installed") && games.length) out.push(["Games", "◆", games])
            if ((filter === "all" || filter === "installed") && apps.length) out.push(["Apps", "■", apps])
            return out
        }
        Text { text: "Apps on this channel play into it wherever they start. An app belongs to one channel; the rest play on Desktop."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap; width: parent.width }
        TextField {
            id: appField
            width: appsDialog.availableWidth
            placeholderText: "Search apps and games, or type a program's name"
            Accessible.name: "Search apps and games"
        }
        Row {
            spacing: 6
            Repeater {
                model: [["all", "All"], ["playing", "Playing now"], ["games", "Games"], ["installed", "Installed"]]
                HudButton {
                    required property var modelData
                    height: 28
                    text: modelData[1]
                    checked: appsDialog.filter === modelData[0]
                    tone: Theme.listen
                    onClicked: appsDialog.filter = modelData[0]
                    Accessible.name: "Show " + modelData[1]
                }
            }
        }
        ScrollView {
            id: appScroll
            width: appsDialog.availableWidth
            // (one height whatever the filter shows: 0.15.0-beta.29, the dialog jumped as each filter was picked)
            height: Math.max(160, Math.min(380, root.height - 400))
            Column {
                id: appColumn
                width: appScroll.width - 12
                spacing: 2
                Repeater {
                    model: appsDialog.sections
                    Column {
                        id: section
                        required property var modelData
                        width: appColumn.width
                        spacing: 2
                        Text {
                            topPadding: 8; bottomPadding: 2
                            text: section.modelData[1] + "  " + Theme.cased(section.modelData[0])
                            color: Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(11); font.weight: Font.DemiBold
                        }
                        Repeater {
                            model: section.modelData[2]
                            Rectangle {
                                id: appRow
                                required property var modelData
                                readonly property string elsewhere: modelData.here ? "" : appsDialog.where(modelData.key)
                                width: section.width; height: 44
                                radius: Theme.clean ? 8 : 0
                                color: rowMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.04) : "transparent"
                                MouseArea { id: rowMouse; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
                                // its picture: the first letter on a colour of its own
                                Rectangle {
                                    x: 6; anchors.verticalCenter: parent.verticalCenter
                                    width: 30; height: 30; radius: Theme.clean ? 8 : 2
                                    color: root.colours[Math.abs(appRow.modelData.key.split("").reduce(function(h, c) { return (h * 31 + c.charCodeAt(0)) | 0 }, 7)) % root.colours.length]
                                    Text { anchors.centerIn: parent; text: (appsDialog.label(appRow.modelData.key)[0] || "?").toUpperCase(); color: "#0b0e13"; font.family: Theme.textFamily; font.pixelSize: Theme.px(14); font.weight: Font.DemiBold }
                                }
                                Column {
                                    x: 46; anchors.verticalCenter: parent.verticalCenter
                                    width: parent.width - 46 - rowButton.width - 16
                                    Text { width: parent.width; elide: Text.ElideRight; text: appRow.modelData.playing ? appRow.modelData.name : appsDialog.label(appRow.modelData.key); color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13) }
                                    Text {
                                        width: parent.width; elide: Text.ElideRight
                                        text: appRow.modelData.here ? "Plays here" : appRow.elsewhere ? "Plays on " + appRow.elsewhere + " now" : appRow.modelData.playing ? "Playing now · on Desktop" : appRow.modelData.kind === "game" ? "Game" : "On Desktop"
                                        color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
                                    }
                                }
                                HudButton {
                                    id: rowButton
                                    anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter
                                    height: 30
                                    text: appRow.modelData.here ? "Remove" : appRow.elsewhere ? "Move here" : "Add"
                                    tone: appRow.modelData.here ? Theme.mute : Theme.listen
                                    // (0.15.0-beta.29: the search is cleared, so what was added shows under "On <channel>")
                                    onClicked: { root.edit("assign_app", [appRow.modelData.key, appRow.modelData.here ? "" : root.channel.id]); if (!appRow.modelData.here) appField.text = "" }
                                    Accessible.name: text + " " + appsDialog.label(appRow.modelData.key)
                                }
                            }
                        }
                    }
                }
            }
        }
        Text {
            visible: appsDialog.sections.length === 0
            width: appsDialog.availableWidth; wrapMode: Text.WordWrap
            text: appField.text.trim() ? "Nothing installed is called that. If it is a program you start yourself, add it by the name it runs as."
                : appsDialog.filter === "playing" ? "Nothing is playing right now. Start the app, and it shows here."
                : appsDialog.filter === "games" ? "No games found. Steam games show once Steam has installed them."
                : "No apps found yet."
            color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
        }
        HudButton {
            readonly property string typed: appField.text.trim()
            visible: typed.length > 0 && !appsDialog.sections.some(function(s) { return s[2].some(function(a) { return a.name.toLowerCase() === typed.toLowerCase() || a.key === typed.toLowerCase() }) })
            width: Math.min(implicitWidth, appsDialog.availableWidth)
            text: "Add the program “" + typed.toLowerCase() + "”"
            // (by the name it runs as, which is in small letters: 0.15.0-beta.29, "Firefox" typed did not match firefox)
            onClicked: { root.edit("assign_app", [typed.toLowerCase(), root.channel.id]); appField.text = "" }
        }
        buttons: [
            HudButton { text: "Microphones and inputs…"; onClicked: root.openInputs(root.channel) },
            HudButton { text: "Done"; tone: Theme.listen; checked: true; onClicked: appsDialog.close() }
        ]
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
