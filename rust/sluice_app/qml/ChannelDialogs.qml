// SPDX-License-Identifier: GPL-3.0-or-later
// The dialogs a channel's ⋯ menu opens (0.15.0-beta.29: three): its name, what plays in it (its apps, and its inputs),
// and removing it.
import QtQuick
import QtQuick.Controls
import Sluice

Item {
    id: root
    property var win: null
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
    // a picture for an app, by what it is
    function iconOf(a) {
        var t = (a.key + " " + (a.name || "")).toLowerCase()
        if (a.kind === "game" || /^(steam|epic|lutris):/.test(a.key)) return "gamepad-2"
        if (/firefox|chrom|brave|vivaldi|edge|opera|librewolf|zen/.test(t)) return "globe"
        if (/spotify|music|rhythm|lollypop|tidal|deezer|strawberry|audacious/.test(t)) return "music"
        if (/discord|vesktop|webcord|teamspeak|mumble|zoom|teams|slack|signal|telegram/.test(t)) return "message-circle"
        if (/vlc|mpv|video|obs|kodi|haruna/.test(t)) return "video"
        return "app-window"
    }
    function edit(op, args) { if (mixer) return mixer.edit(op, JSON.stringify(args)); return "" }
    function openRename(c) { channelId = c.id; nameField.text = c.label; renameDialog.open(); nameField.start() }
    function openInputs(c) { channelId = c.id; appsDialog.close(); inputsDialog.open() }
    function openApps(c) { channelId = c.id; inputsDialog.close(); appField.text = ""; appsDialog.open() }
    // What plays here: a channel with inputs (the Mic), and Desktop, start with the inputs; the others with their apps
    function openWhat(c) { if (c.id === "desktop" || (c.devices || []).length > 0) openInputs(c); else openApps(c) }
    function openRemove(c) { channelId = c.id; removeDialog.open() }

    SluiceDialog {
        id: renameDialog
        title: root.channel ? "Rename " + root.channel.label : "Rename"
        dialogWidth: 420
        Words { width: parent.width; wrapMode: Text.WordWrap; text: "The name shows here and in OBS (“Sluice: " + (nameField.text || "…") + "”)."; color: Theme.dim }
        TextBox { id: nameField; width: parent.width; maximumLength: 24; hint: "Channel name"; onAccepted: okButton.activate() }
        // (0.15.0-beta.29: an empty name said nothing; the button was only greyed)
        Words { visible: nameField.text.trim().length === 0; text: "Type a name to go on."; color: Theme.yellow }
        buttons: [
            HudButton { text: "Cancel"; onClicked: renameDialog.close() },
            HudButton {
                id: okButton
                text: "Done"; checked: true
                enabled: nameField.text.trim().length > 0
                onClicked: {
                    if (root.channel && nameField.text.trim() !== root.channel.label) root.edit("rename_channel", [root.channel.id, nameField.text])
                    renameDialog.close()
                }
            }
        ]
    }
    SluiceDialog {
        id: inputsDialog
        title: root.channel ? "Microphones and inputs in " + root.channel.label : "Inputs"
        dialogWidth: 480
        Text { text: "Microphones and other inputs that play into this channel. “What … plays” is the sound of one of your outputs."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); wrapMode: Text.WordWrap; width: parent.width }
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
            Text { visible: root.inputs.length > 0; topPadding: 8; text: "Microphones and inputs"; color: Theme.dim; font.family: Theme.mediumFamily; font.pixelSize: Theme.px(12) }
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
            Text { visible: root.monitors.length > 0; topPadding: 8; text: "What your outputs play"; color: Theme.dim; font.family: Theme.mediumFamily; font.pixelSize: Theme.px(12) }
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
            Text { visible: !root.sources.length; text: "The list fills in once Sluice's audio is running."; color: Theme.faint; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); width: parent.width; wrapMode: Text.WordWrap }
        }
        buttons: [
            HudButton { visible: root.channel !== null && root.channel.id !== "desktop"; text: "Apps and games…"; onClicked: root.openApps(root.channel) },
            HudButton { text: "Done"; checked: true; onClicked: inputsDialog.close() }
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
    // Move here when it is on another channel. A Steam game Sluice has no name for is "Steam game <number> (not installed)" (0.16.0-beta.2).
    SluiceDialog {
        id: appsDialog
        function assign(key, add) {
            root.edit("assign_app", [key, add ? root.channel.id : ""])
            if (add) appField.text = ""
        }
        title: root.channel ? "Add apps to " + root.channel.label : "Apps"
        dialogWidth: 560
        property var installed: []
        property string filter: "all"
        onVisibleChanged: if (visible && root.mixer) {
            installed = root.mixer.demo ? [
                { name: "Baldur's Gate 3", key: "steam:1086940", kind: "game", from: "steam" }, { name: "Counter-Strike 2", key: "steam:730", kind: "game", from: "steam" },
                { name: "Rocket League", key: "epic:sugar", kind: "game", from: "epic", aliases: ["rocketleague.exe"] },
                { name: "Discord", key: "discord", kind: "app" }, { name: "Firefox Web Browser", key: "firefox", kind: "app" },
                { name: "OBS Studio", key: "obs", kind: "app" }, { name: "Spotify", key: "spotify", kind: "app" },
                { name: "VLC media player", key: "vlc", kind: "app" }] : JSON.parse(root.mixer.installed_apps(true) || "[]")
            filter = "all"
        }
        function label(key) {
            var e = installed.find(function(x) { return x.key === key }) || root.apps.map(function(a) { return { key: a[0], name: a[1] } }).find(function(x) { return x.key === key })
            if (e && e.name && e.name.indexOf("steam:") !== 0) return e.name.replace(/\s*[—–-]\s*steam_app_\d+/, "")
            // (0.16.0-beta.2: with its number, so two of them can be told apart)
            return key.indexOf("steam:") === 0 ? "Steam game " + key.slice(6) + " (not installed)" : key
        }
        // the channel an app plays on now (another one than this), or ""
        function where(key) {
            var c = root.channels.find(function(c) { return c !== null && root.channel && c.id !== root.channel.id && (c.apps || []).indexOf(key) >= 0 })
            return c ? c.label : ""
        }
        readonly property var mine: root.channel ? (root.channel.apps || []) : []
        // (0.16.0-beta.10) by where a game comes from: Steam, Epic, Lutris, Bottles, each only when it has any
        readonly property var launchers: [["steam", "Steam"], ["epic", "Epic"], ["lutris", "Lutris"], ["bottles", "Bottles"]]
        readonly property var filters: [["all", "All"], ["playing", "Playing now"]].concat(launchers.filter(function(l) { return installed.some(function(a) { return a.from === l[0] }) }), [["other", "Other apps"]])
        // the sections: [title, list]
        readonly property var sections: {
            var q = appField.text.trim().toLowerCase(), keys = {}, playing = [], games = [], apps = []
            for (var m = 0; m < mine.length; m++) keys[mine[m]] = true
            function fits(a) { return !q || label(a.key).toLowerCase().indexOf(q) >= 0 || a.key.toLowerCase().indexOf(q) >= 0 }
            root.apps.forEach(function(a) {
                // (a Steam game playing now: its name without Steam's number, and not listed again under Games)
                var steam = /steam_app_(\d+)/.exec(a[0] + " " + a[1])
                var known = steam ? installed.find(function(x) { return x.key === "steam:" + steam[1] })
                    // (0.16.0-beta.10: an Epic, Lutris or Bottles game plays under its program's name, and is listed once)
                    : installed.find(function(x) { return x.key !== a[0].toLowerCase() && (x.aliases || []).indexOf(a[0].toLowerCase()) >= 0 })
                if (known && mine.indexOf(known.key) >= 0) return
                var e = { key: known ? known.key : a[0], name: known ? known.name : a[1].replace(/\s*[—–-]\s*steam_app_\d+/, ""), kind: steam ? "game" : "app", playing: true }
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
            function from(where) { return games.concat(apps).filter(function(a) { return (a.from || "") === where }) }
            if (filter === "all" && have.length) out.push(["On " + (root.channel ? root.channel.label : "this channel"), have])
            if ((filter === "all" || filter === "playing") && playing.length) out.push(["Playing now", playing])
            for (var f = 0; f < launchers.length; f++) {
                var list = from(launchers[f][0])
                if ((filter === "all" || filter === launchers[f][0]) && list.length) out.push([launchers[f][1], list])
            }
            var other = from("")
            if ((filter === "all" || filter === "other") && other.length) out.push(["Other apps", other])
            return out
        }
        Words { width: parent.width; wrapMode: Text.WordWrap; text: "An app belongs to one channel. It plays there wherever it starts; the rest play on Desktop."; color: Theme.dim }
        TextBox { id: appField; width: appsDialog.availableWidth; height: Theme.px(38); icon: "search"; hint: "Search your games and apps, or type a program's name" }
        Flow {
            width: appsDialog.availableWidth; spacing: 6
            Repeater {
                model: appsDialog.filters
                HudButton { required property var modelData; height: Theme.px(28); flat: !checked; text: modelData[1]; checked: appsDialog.filter === modelData[0]; onClicked: appsDialog.filter = modelData[0]; Accessible.name: "Show " + modelData[1] }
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
                            text: section.modelData[0]
                            color: Theme.dim; font.family: Theme.mediumFamily; font.pixelSize: Theme.px(12)
                        }
                        Repeater {
                            model: section.modelData[1]
                            Rectangle {
                                id: appRow
                                required property var modelData
                                readonly property string elsewhere: modelData.here ? "" : appsDialog.where(modelData.key)
                                width: section.width; height: Theme.px(52)
                                radius: 9
                                color: rowMouse.containsMouse ? Theme.hover : "transparent"
                                MouseArea { id: rowMouse; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
                                Rectangle {
                                    x: 6; anchors.verticalCenter: parent.verticalCenter
                                    width: 34; height: 34; radius: 8; color: "#26272b"
                                    Icon { anchors.centerIn: parent; size: 17; color: "#d4d5d8"; name: root.iconOf(appRow.modelData) }
                                }
                                Column {
                                    x: 52; anchors.verticalCenter: parent.verticalCenter
                                    width: parent.width - 52 - rowButton.width - 16
                                    Text { width: parent.width; elide: Text.ElideRight; text: appRow.modelData.playing ? appRow.modelData.name : appsDialog.label(appRow.modelData.key); color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13) }
                                    Text {
                                        width: parent.width; elide: Text.ElideRight
                                        text: appRow.modelData.here ? "On this channel" : appRow.elsewhere ? "On " + appRow.elsewhere : appRow.modelData.playing ? "Playing now, on Desktop" : appRow.modelData.kind === "game" ? "Not on a channel yet" : "Plays on Desktop"
                                        color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                                    }
                                }
                                HudButton {
                                    id: rowButton
                                    anchors.right: parent.right; anchors.rightMargin: 6; anchors.verticalCenter: parent.verticalCenter
                                    height: Theme.px(28)
                                    text: appRow.modelData.here ? "Remove" : appRow.elsewhere ? "Move here" : "Add"
                                    checked: !appRow.modelData.here && !appRow.elsewhere && !!appRow.modelData.playing
                                    // (0.15.0-beta.29: the search is cleared, so what was added shows under "On <channel>")
                                    // (0.16.0-beta.2) done by the dialog: the edit makes the list again, this row goes, and what
                                    // was left of its handler could not see the search ("appField is not defined")
                                    onClicked: appsDialog.assign(appRow.modelData.key, !appRow.modelData.here)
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
                : "No apps found yet."
            color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        }
        HudButton {
            readonly property string typed: appField.text.trim()
            visible: typed.length > 0 && !appsDialog.sections.some(function(s) { return s[1].some(function(a) { return a.name.toLowerCase() === typed.toLowerCase() || a.key === typed.toLowerCase() }) })
            width: Math.min(implicitWidth, appsDialog.availableWidth)
            text: "Add the program “" + typed.toLowerCase() + "”"
            // (by the name it runs as, which is in small letters: 0.15.0-beta.29, "Firefox" typed did not match firefox)
            onClicked: { root.edit("assign_app", [typed.toLowerCase(), root.channel.id]); appField.text = "" }
        }
        buttons: [
            HudButton { text: appsDialog.availableWidth < 340 ? "Inputs…" : "Microphones and inputs…"; onClicked: root.openInputs(root.channel) },
            HudButton { text: "Done"; checked: true; onClicked: appsDialog.close() }
        ]
    }
    SluiceDialog {
        id: removeDialog
        title: root.channel ? "Remove " + root.channel.label + "?" : "Remove"
        dialogWidth: 420
        Text { text: "Its apps go back to Desktop, and “Sluice: " + (root.channel ? root.channel.label : "") + "” disappears from OBS."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); wrapMode: Text.WordWrap; width: parent.width }
        buttons: [
            HudButton { text: "Cancel"; onClicked: removeDialog.close() },
            HudButton { text: "Remove"; checked: true; tone: Theme.stream; onClicked: { var c = root.channel; removeDialog.close(); root.win.removeChannel(c) } }
        ]
    }
}
