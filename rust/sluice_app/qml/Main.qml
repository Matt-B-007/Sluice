// SPDX-License-Identifier: GPL-3.0-or-later
// Sluice's window (0.15.0-beta.16: Qt Quick, hosted by Rust). The microphone, the voice chain and the audio health on top;
// the channels' cards; where each mix goes on the right. Both looks: Console and Clean (with Glass).
import QtQuick
import QtQuick.Controls
import QtQuick.Window
import Sluice

ApplicationWindow {
    id: win
    // Qt's own controls (lists, switches, sliders, menus) in Sluice's dark colours, in both looks
    palette.window: Theme.clean ? "#1c1e24" : "#0b0e13"
    palette.windowText: Theme.text
    palette.base: Theme.clean ? "#2a2d35" : "#111720"
    palette.alternateBase: Theme.clean ? "#30333b" : "#151c26"
    palette.text: Theme.text
    palette.button: Theme.clean ? "#30333b" : "#151c26"
    palette.buttonText: Theme.text
    palette.highlight: Theme.listen
    palette.highlightedText: "#ffffff"
    palette.mid: Theme.edgeHi
    palette.dark: Theme.edge
    palette.light: Theme.clean ? "#3a3d46" : "#1d2530"
    palette.placeholderText: Theme.dim
    width: 1440; height: 900
    minimumWidth: 1000; minimumHeight: 640
    visible: !mixer.minimized
    title: "Sluice"
    color: Theme.bg

    Mixer { id: theMixer }
    property alias mixer: theMixer
    readonly property var settings: mixer.state ? JSON.parse(mixer.state) : ({})
    readonly property var channels: settings.channels || []
    readonly property var mixes: (settings.mixes || []).filter(function(m) { return m.id === "monitor" || m.id === "stream" })
    readonly property var micChannel: channels.find(function(c) { return (c.devices || []).length > 0 }) || null
    property string showing: "both"
    Binding { target: Theme; property: "look"; value: mixer.look }
    Binding { target: Theme; property: "glass"; value: mixer.glass }
    Binding { target: Theme; property: "dataDir"; value: mixer.data_dir }
    Binding { target: Theme; property: "textSize"; value: win.settings.text_size || "normal" }
    Binding { target: Theme; property: "reduce"; value: !!win.settings.reduce_effects }
    Binding { target: Theme; property: "accentKey"; value: win.settings.accent || "plasma" }
    Binding { target: Theme; property: "smoothness"; value: win.settings.smoothness || "smooth" }
    Binding { target: Theme; property: "levelUnits"; value: win.settings.level_units || "both" }
    Binding { target: Theme; property: "readoutMode"; value: win.settings.readout_mode || "auto" }
    Binding { target: Theme; property: "readoutAll"; value: win.settings.readout_all || "A" }
    Binding { target: Theme; property: "readoutEach"; value: win.settings.readout_each || ({}) }
    readonly property bool micMuted: !!win.engineLive.mic_muted
    function edit(op, args) { return mixer.edit(op, JSON.stringify(args)) }

    // Ctrl+M: mute or unmute your microphone (as in the Python window)
    Shortcut { sequence: "Ctrl+M"; context: Qt.ApplicationShortcut; onActivated: mixer.set_mic_muted(!mixer.mic_muted()) }
    Shortcut { sequence: "Ctrl+,"; onActivated: settingsWindow.show() }
    Shortcut { sequence: "Ctrl+H"; onActivated: win.toggleHear() }
    Shortcut { sequence: "Ctrl+Shift+G"; onActivated: win.say(mixer.mark_glitch()) }
    Shortcut { sequence: "F11"; onActivated: win.toggleFullScreen() }
    Shortcut { sequence: "F1"; onActivated: win.showShortcuts() }
    property bool widgetsShown: true
    function toggleHear() {
        var on = !mixer.hear_broadcast()
        mixer.set_hear_broadcast(on)
        win.say(on ? "Hear my stream: your headphones play what your audience hears (Ctrl+H to go back)." : "Your headphones play your Listen mix again.")
    }
    function toggleFullScreen() { if (win.visibility === Window.FullScreen) win.showNormal(); else win.showFullScreen() }
    function say(text) { textDialog.title = "Sluice"; textDialog.notes = text; textDialog.open() }
    function showShortcuts() {
        textDialog.title = "Keyboard shortcuts"
        textDialog.notes = "| Keys | What they do |\n|---|---|\n| Ctrl+M | Mute or unmute your microphone |\n| Ctrl+H | Hear my stream (your headphones play Broadcast) |\n" +
            "| Ctrl+, | Settings |\n| Ctrl+Shift+G | I heard a glitch (a mark in the log) |\n| F11 | Full screen |\n| F1 | These shortcuts |\n| Ctrl+Q | Quit |\n" +
            "| Meta+Shift+M | Mute my microphone, from anywhere (the desktop's shortcut; KDE: System Settings › Shortcuts › Sluice) |\n" +
            "| Meta+Shift+O | The On Air panel, from anywhere |\n\nOn a dial: drag up or down, the mouse wheel, or the arrow keys; a double-click puts it back to 100%."
        textDialog.open()
    }
    function showAbout() {
        textDialog.title = "About Sluice"
        textDialog.notes = "**Sluice " + mixer.version + "**\n\nA virtual audio mixer for PipeWire: channels, a Listen mix, a Broadcast mix and voice effects, with OBS built in.\n\n" +
            "Free software under the GNU General Public License, version 3 or later. Third-party parts and their licences: docs/THIRD-PARTY.md.\n\n" +
            "[Project page](https://github.com/Matt-B-007/Sluice)"
        textDialog.open()
    }
    Shortcut { sequence: "Ctrl+Q"; onActivated: Qt.quit() }

    // the sound now. In the demo: some movement, as the screenshots have (the engine's levels come in the next step)
    property var levels: ({})
    property real phase: 0
    readonly property var demoSound: ({ game: 0.7, chat: 0.45, music: 0.55, browser: 0.3, mic: 0.6, system: 0.1, desktop: 0.35 })
    Timer {
        interval: Theme.frameMs; repeat: true; running: mixer.demo && mixer.snapshot === ""
        onTriggered: { win.phase += 0.05; win.levels = win.demoLevels(win.phase) }
    }
    function demoLevels(t) {
        var out = {}
        for (var i = 0; i < channels.length; i++) {
            var c = channels[i], base = demoSound[c.id] || 0.3
            var v = Math.max(0, Math.min(1, base * (0.75 + 0.25 * Math.sin(t * 3 + i * 1.7))))
            out[c.id] = { monitor: c.mutes && c.mutes.monitor ? 0 : v, stream: c.mutes && c.mutes.stream ? 0 : v * 0.95 }
        }
        out.__in = -18 + 6 * Math.sin(t * 2); out.__out = -14 + 4 * Math.sin(t * 2)
        return out
    }
    Component.onCompleted: if (mixer.demo) levels = demoLevels(0.6)

    Item {   // everything in the window (a snapshot is taken of this)
    id: shell
    anchors.fill: parent
    Backdrop { id: theBackdrop; anchors.fill: parent; wallpaper: mixer.wallpaper; picture: win.settings.wallpaper_picture || "" }

    Item {
        id: page
        anchors.fill: parent
        anchors.margins: 24
        TopBar {
            id: top
            width: parent.width
            version: mixer.version
            demo: mixer.demo
            skipped: win.settings.skipped_version || ""
            show: win.showing
            onOpenSettings: settingsWindow.show()
            onOpenHelp: function(from) { helpMenu.popup(from, 0, from.height) }
            onChooseShow: function(which) { win.showing = which }
            onOpenOnAir: function(from) { onAirPanel.open() }
            update: win.update
            onUpdateClicked: settingsWindow.show()
            healthy: mixer.demo || !!win.engineLive.running
            healthText: mixer.demo ? "All good" : (win.engineLive.running ? ((win.engineLive.xruns_ours || 0) > 0 ? "Crackles" : "All good") : (win.engineLive.status || "Starting"))
        }
        Row {
            id: youBand
            anchors.top: top.bottom; anchors.topMargin: 36
            width: parent.width
            height: 192
            spacing: 14
            Panel {
                id: micPanel
                width: 420; height: parent.height
                tone: Theme.live
                backdrop: theBackdrop
                Row {
                    anchors.fill: parent
                    spacing: 18
                    MicRing {
                        width: 150; height: 150
                        anchors.verticalCenter: parent.verticalCenter
                        muted: win.micMuted
                        level: win.micChannel && win.levels[win.micChannel.id] ? win.levels[win.micChannel.id].stream : 0
                        onClicked: mixer.set_mic_muted(!win.micMuted)
                    }
                    Column {
                        anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 168
                        spacing: 6
                        Text { text: Theme.cased("Microphone"); color: Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(11)}
                        Text {
                            width: parent.width
                            text: Theme.cased(win.micMuted ? "Muted" : (win.micChannel && win.micChannel.mutes.stream ? "Not on stream" : "Live on stream"))
                            color: Theme.text; font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily
                            font.pixelSize: Theme.px(Theme.clean ? 26 : 24); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 3
                            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 14
                        }
                        Text { width: parent.width; wrapMode: Text.WordWrap; text: "You don't hear yourself · Ctrl+M to mute"; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)}
                        Row {
                        spacing: 6
                        HudButton {
                            text: "⧉"
                            width: 34; height: 30
                            onClicked: win.edit("add_widget", ["mic", "", ""])
                            Accessible.name: "Put the microphone on the desktop"
                        }
                        HudButton {
                            id: micDevice
                            height: 30
                            text: win.micChannel ? (win.micChannel.devices[0] === "" ? "Default mic ▾" : win.sourceName(win.micChannel.devices[0]) + " ▾") : "Add a microphone ▾"
                            onClicked: if (win.micChannel) dialogs.openInputs(win.micChannel)
                            Accessible.name: "Change the microphone"
                        }
                        }
                    }
                }
            }
            Panel {
                width: parent.width - micPanel.width - healthPanel.width - 2 * parent.spacing
                height: parent.height
                tone: Theme.listen
                backdrop: theBackdrop
                Text { id: chainTitle; text: Theme.clean ? "Voice chain" : "// VOICE CHAIN"; color: Theme.clean ? Theme.text : Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(Theme.clean ? 13 : 11); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2 }
                VoiceChain {
                    anchors.top: chainTitle.bottom; anchors.topMargin: 12
                    width: parent.width
                    effects: win.micChannel ? (win.micChannel.effects || []) : []
                    inDb: win.levels.__in !== undefined ? win.levels.__in : -90
                    outDb: win.levels.__out !== undefined ? win.levels.__out : -90
                    muted: win.micMuted
                    tint: win.micChannel ? win.micChannel.color : Theme.live
                    activity: win.engineLive.activity || ({})
                    onOpenEffects: if (win.micChannel) win.openEffects(win.micChannel)
                }
            }
            Panel {
                id: healthPanel
                width: 300; height: parent.height
                tone: Theme.live
                backdrop: theBackdrop
                Column {
                    spacing: 10
                    width: parent.width
                    Text { text: Theme.clean ? "Audio health" : "// AUDIO HEALTH"; color: Theme.clean ? Theme.text : Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(Theme.clean ? 13 : 11); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2 }
                    Text { text: Theme.cased("Audio healthy"); color: Theme.text; font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily; font.pixelSize: Theme.px(20); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2 }
                    Row {
                        spacing: 34
                        Repeater {
                            model: [["11 ms", "Delay"], ["48 kHz", "Quality"], ["0", "Crackles"]]
                            Column {
                                required property var modelData
                                Text { anchors.horizontalCenter: parent.horizontalCenter; text: modelData[0]; color: Theme.text; font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily; font.pixelSize: Theme.px(17); font.weight: Font.DemiBold }
                                Text { anchors.horizontalCenter: parent.horizontalCenter; text: Theme.cased(modelData[1]); color: Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(10)}
                            }
                        }
                    }
                }
            }
        }
        Row {
            id: mixLine
            anchors.top: youBand.bottom; anchors.topMargin: 14
            spacing: 16
            Text { text: Theme.clean ? "The mix" : "// THE MIX"; color: Theme.clean ? Theme.text : Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(Theme.clean ? 13 : 11); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2 }
            Text { text: "Drag a dial up or down to set its level. The " + (Theme.clean ? "inner" : "lit") + " ring is the sound right now."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)}
        }
        Flickable {
            id: cards
            anchors.top: mixLine.bottom; anchors.topMargin: 12
            anchors.bottom: parent.bottom
            width: parent.width - outputs.width - 24
            contentHeight: grid.implicitHeight
            clip: true
            boundsBehavior: Flickable.StopAtBounds
            Grid {
                id: grid
                // (the last tile adds a channel)
                width: parent.width
                columns: Math.max(1, Math.floor(width / 340))
                spacing: 14
                Repeater {
                    model: win.channels
                    delegate: ChannelCard {
                        required property var modelData
                        channel: modelData
                        width: (grid.width - (grid.columns - 1) * grid.spacing) / grid.columns
                        levels: win.levels[modelData.id] || ({})
                        mixer: theMixer
                        backdrop: theBackdrop
                        showing: win.showing
                        onEffectsRequested: win.openEffects(modelData)
                        onMenuRequested: function(from) { cardMenu.channel = modelData; cardMenu.popup(from, 0, from.height) }
                    }
                }
                Item {
                    width: (grid.width - (grid.columns - 1) * grid.spacing) / grid.columns
                    height: 120
                    HudButton {
                        anchors.centerIn: parent
                        text: "+ Add a channel"
                        tone: Theme.listen
                        onClicked: dialogs.openAdd()
                    }
                }
            }
        }
        Column {
            id: outputs
            anchors.top: mixLine.bottom; anchors.topMargin: 12
            anchors.right: parent.right
            width: 300
            spacing: 14
            Repeater {
                model: win.mixes
                OutputBlock {
                    required property var modelData
                    mix: modelData
                    width: outputs.width
                    mixer: theMixer
                    backdrop: theBackdrop
                    sinks: win.engineLive.sinks || []
                    live: mixer.demo ? 0.6 : (win.levels.__mixes && win.levels.__mixes[modelData.id] !== undefined && win.levels.__mixes[modelData.id] > -60 ? Theme.dbToPos(win.levels.__mixes[modelData.id]) : 0)
                }
            }
        }
    }
    }
    Rectangle {   // a problem with the settings, said plainly
        visible: mixer.problem !== ""
        anchors.bottom: parent.bottom; width: parent.width; height: 30
        color: "#40ff453a"
        Text { anchors.centerIn: parent; text: mixer.problem; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)}
    }
    SettingsWindow { id: settingsWindow; mixer: theMixer; settings: win.settings; update: win.update }

    function sourceName(name) {
        var list = win.engineLive.sources || []
        for (var i = 0; i < list.length; i++) if (list[i][0] === name) return list[i][1]
        return name
    }
    property string effectsChannel: ""
    function openEffects(channel) { effectsChannel = channel.id; effectsWindow.show(); effectsWindow.raise() }
    EffectsWindow {
        id: effectsWindow
        mixer: theMixer
        channel: win.channels.find(function(c) { return c.id === win.effectsChannel }) || null
        activity: win.engineLive.activity || ({})
    }
    ChannelDialogs { id: dialogs; parent: shell; anchors.fill: parent; mixer: theMixer; live: win.engineLive; channels: win.channels }
    Menu {
        id: cardMenu
        property var channel: null
        MenuItem { text: "Rename…"; onTriggered: dialogs.openRename(cardMenu.channel) }
        MenuItem { text: "Colour…"; onTriggered: dialogs.openColour(cardMenu.channel) }
        MenuItem { text: "Inputs…"; onTriggered: dialogs.openInputs(cardMenu.channel) }
        MenuItem { text: "Apps…"; enabled: cardMenu.channel && cardMenu.channel.id !== "desktop"; onTriggered: dialogs.openApps(cardMenu.channel) }
        MenuItem { text: "Effects…"; onTriggered: win.openEffects(cardMenu.channel) }
        MenuItem { text: "Put Broadcast on the desktop"; onTriggered: win.edit("add_widget", ["channel", "stream", cardMenu.channel.id]) }
        MenuItem { text: "Put Listen on the desktop"; onTriggered: win.edit("add_widget", ["channel", "monitor", cardMenu.channel.id]) }
        MenuSeparator {}
        MenuItem { text: "Remove channel…"; enabled: cardMenu.channel && cardMenu.channel.id !== "desktop"; onTriggered: dialogs.openRemove(cardMenu.channel) }
    }
    Menu {
        id: helpMenu
        property string autostart: "off"
        property bool hearing: false
        onAboutToShow: { autostart = mixer.autostart_state(); hearing = mixer.hear_broadcast() }
        MenuItem { text: "Set up your apps…"; onTriggered: appSetup.start() }
        MenuItem { text: "Hear my stream (Ctrl+H)"; checkable: true; checked: helpMenu.hearing; onTriggered: win.toggleHear() }
        MenuItem { text: "Refresh devices and apps"; onTriggered: { mixer.refresh_audio(); win.say("Looked at your devices and apps again.") } }
        MenuItem { text: "I heard a glitch (Ctrl+Shift+G)"; onTriggered: win.say(mixer.mark_glitch()) }
        Menu {
            title: "Desktop widgets"
            MenuItem { text: win.widgetsShown ? "Hide my widgets" : "Show my widgets"; onTriggered: win.widgetsShown = !win.widgetsShown }
            MenuItem { text: "Close all widgets"; enabled: (win.settings.desktop_widgets || []).length > 0; onTriggered: win.edit("close_all_widgets", []) }
        }
        Menu {
            title: "Window"
            MenuItem { text: "Full screen (F11)"; checkable: true; checked: win.visibility === Window.FullScreen; onTriggered: win.toggleFullScreen() }
            MenuItem { text: "Reset window size"; onTriggered: { win.showNormal(); win.width = 1440; win.height = 900 } }
            MenuItem { text: "Hide to tray"; enabled: tray.up; onTriggered: win.hide() }
        }
        Menu {
            title: "Open folder"
            MenuItem { text: "Settings"; onTriggered: Qt.openUrlExternally(mixer.folder("settings")) }
            MenuItem { text: "Logs"; onTriggered: Qt.openUrlExternally(mixer.folder("logs")) }
        }
        MenuItem { text: "Reset all settings to the defaults…"; onTriggered: resetDialog.open() }
        MenuItem { text: "Check my setup…"; onTriggered: { textDialog.title = "Setup check"; textDialog.notes = "```\n" + mixer.cli(JSON.stringify(["--diagnose"])) + "\n```"; textDialog.open() } }
        MenuItem { text: "Report a problem…"; onTriggered: reportDialog.start() }
        MenuItem { text: "Controllers (MIDI)…"; onTriggered: controllersDialog.open() }
        MenuItem { text: "What's new"; onTriggered: { whatsNew.notes = mixer.whats_new(); whatsNew.open() } }
        MenuItem { text: "Show the first-run tour"; onTriggered: { tour.step = 0; tour.visible = true } }
        MenuItem { text: "Keyboard shortcuts (F1)"; onTriggered: win.showShortcuts() }
        MenuItem { text: "About Sluice"; onTriggered: win.showAbout() }
        MenuItem { text: "Project page"; onTriggered: Qt.openUrlExternally("https://github.com/Matt-B-007/Sluice") }
        MenuItem { text: "Join the Discord"; onTriggered: Qt.openUrlExternally("https://discord.gg/awDvJ5Vj2S") }
        Menu {
            title: "Start Sluice when I log in"
            Repeater {
                model: [["off", "No"], ["window", "Yes, with its window"], ["minimized", "Yes, minimized"]]
                MenuItem {
                    required property var modelData
                    text: modelData[1]; checkable: true
                    checked: helpMenu.autostart === modelData[0]
                    onTriggered: { mixer.cli(JSON.stringify(["--autostart", modelData[0]])); helpMenu.autostart = mixer.autostart_state() }
                }
            }
        }
        MenuItem { text: "Add Sluice to the applications menu"; onTriggered: { textDialog.title = "Applications menu"; textDialog.notes = mixer.cli(JSON.stringify(["--install-desktop"])); textDialog.open() } }
        MenuItem { text: "Uninstall Sluice…"; onTriggered: uninstallDialog.start() }
        MenuSeparator {}
        MenuItem { text: "Keyboard: Ctrl+M mute mic · Ctrl+, Settings · Ctrl+Q quit"; enabled: false }
    }
    OnAirPanel { id: onAirPanel; parent: shell; mixer: theMixer; settings: win.settings; live: win.engineLive }
    Tour {
        id: tour
        parent: shell
        anchors.fill: parent
        z: 90
        mixer: theMixer
        visible: mixer.snapshot === "" && (win.settings.hints_seen || []).indexOf("firstrun") < 0
    }
    WhatsNew { id: whatsNew; parent: shell; mixer: theMixer }
    TextDialog { id: textDialog; parent: shell }
    SluiceDialog {
        id: resetDialog
        parent: shell
        title: "Reset all settings"
        Text {
            width: resetDialog.availableWidth; wrapMode: Text.WordWrap
            color: Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
            text: "Put every setting back to how a fresh Sluice starts? That means the default channels, levels, effects, look and options. Your controller assignments and desktop widgets are kept, and your current settings are kept as config.before-reset.json."
        }
        buttons: [
            HudButton { text: "Cancel"; onClicked: resetDialog.close() },
            HudButton { text: "Reset"; tone: Theme.mute; onClicked: { resetDialog.close(); win.say(mixer.reset_settings()) } }
        ]
    }
    UninstallDialog { id: uninstallDialog; parent: shell; mixer: theMixer }
    AppSetupDialog { id: appSetup; parent: shell; mixer: theMixer; channels: win.channels; settings: win.settings }
    ReportDialog { id: reportDialog; parent: shell; mixer: theMixer }
    ControllersDialog { id: controllersDialog; parent: shell; mixer: theMixer; channels: win.channels }

    // updates: checked once a day at start (Settings › Updates), shown as a pill in the top bar
    property var update: ({})
    Timer {
        interval: 500; repeat: true; running: true
        onTriggered: { var t = mixer.update_state(); if (t) win.update = JSON.parse(t) }
    }
    Timer {
        interval: 15000; running: !mixer.demo && mixer.snapshot === "" && !!win.settings.check_daily
        onTriggered: mixer.check_daily(!!win.settings.auto_update)
    }

    // the tray (optional: see Tray.qml), and what closing the window does (Settings › Closing the window)
    Loader {
        id: tray
        source: mixer.snapshot === "" ? "qrc:/qt/qml/Sluice/qml/Tray.qml" : ""
        readonly property bool up: status === Loader.Ready && item.available
        onLoaded: {
            item.window = win
            item.mixer = theMixer
            item.dataDir = Qt.binding(function() { return mixer.data_dir })
            item.state = Qt.binding(function() {
                if (!mixer.demo && !win.engineLive.running) return "disconnected"
                if (win.micMuted) return "muted"
                var mic = win.micChannel
                return mic && win.levels[mic.id] && win.levels[mic.id].stream > 0.25 ? "talking" : "idle"
            })
            item.dot = Qt.binding(function() { return (win.engineLive.errors || []).length ? "warning" : "" })
            item.tooltip = Qt.binding(function() { return "Sluice: " + (win.micMuted ? "microphone muted" : "microphone live") })
            item.toggleWindow.connect(function() { if (win.visible) win.hide(); else { win.show(); win.raise(); win.requestActivate() } })
            item.openOnAir.connect(function() { win.show(); onAirPanel.open() })
            item.quitSluice.connect(function() { win.quitting = true; Qt.quit() })
        }
    }
    property bool quitting: false
    // --minimized (login): to the tray when you chose to keep Sluice there and a tray is shown, otherwise to the taskbar
    Timer {
        interval: 1500; running: mixer.minimized; repeat: false
        onTriggered: if (!(tray.up && (win.settings.close_action || "tray") !== "quit")) win.showMinimized()
    }

    // widgets left on the desktop (not in a snapshot)
    Instantiator {
        model: mixer.snapshot === "" ? (win.settings.desktop_widgets || []) : []
        delegate: DesktopWidget {
            required property var modelData
            spec: modelData
            mixer: theMixer
            channels: win.channels
            mixes: win.mixes
            levels: win.levels
            micMuted: win.micMuted
            visible: win.widgetsShown
        }
    }
    onClosing: function(close) {
        // "Keep Sluice running in the tray": the window hides and Sluice keeps mixing (only with a tray to bring it back)
        if (!quitting && (win.settings.close_action || "tray") !== "quit" && tray.up) {
            close.accepted = false
            win.hide()
        } else {
            Qt.quit()  // (the application does not quit by itself when its last window closes: see app.cpp)
        }
    }
    Timer {
        // after an update, once: what's new in this version (not on the first start, and not in the demo or a snapshot)
        interval: 800; running: true
        onTriggered: {
            var seen = win.settings.notified_version || ""
            if (!mixer.demo && mixer.snapshot === "" && seen !== "" && seen !== mixer.version) {
                whatsNew.notes = mixer.whats_new()
                if (whatsNew.notes) whatsNew.open()
            } else if (!mixer.demo && seen === "") {
                mixer.edit("set_notified_version", JSON.stringify([mixer.version]))
            }
        }
    }

    // the control socket: sluice ctl, Stream Deck buttons (answered here; "show" raises the window, "on-air" opens On Air)
    Timer {
        interval: 50; repeat: true; running: true
        onTriggered: {
            var asked = mixer.poll_control()
            if (asked.indexOf("show") >= 0) { win.show(); win.raise(); win.requestActivate() }
            if (asked.indexOf("on-air") >= 0) { if (onAirPanel.visible) onAirPanel.close(); else onAirPanel.open() }
        }
    }

    // a signal (logout, kill, Ctrl+C) or SLUICE_QUIT_AFTER: quit as if closed (the engine gives back what it changed)
    Timer { interval: 200; repeat: true; running: true; onTriggered: if (mixer.should_quit()) Qt.quit() }

    // the engine's levels, 20 times a second (the demo has its own movement)
    property var engineLive: ({})
    Timer {
        interval: Theme.frameMs; repeat: true; running: !mixer.demo
        onTriggered: {
            var text = mixer.live()
            if (!text) return
            var l = JSON.parse(text)
            win.engineLive = l
            var out = {}
            for (var i = 0; i < win.channels.length; i++) {
                var c = win.channels[i], pair = l.channels[c.id] || [-90, -90]
                var lv = {}
                var mixes = ["monitor", "stream"]
                for (var j = 0; j < mixes.length; j++) {
                    var m = mixes[j]
                    var muted = c.mutes && c.mutes[m]
                    var db = muted ? -90 : pair[0] + (c.levels && c.levels[m] !== undefined ? c.levels[m] : 0)
                    lv[m] = db <= -60 ? 0 : Theme.dbToPos(db)
                }
                out[c.id] = lv
            }
            if (win.micChannel && l.channels[win.micChannel.id]) {
                out.__in = l.channels[win.micChannel.id][1]
                out.__out = l.channels[win.micChannel.id][0]
            }
            out.__mixes = l.mixes || {}
            win.levels = out
        }
    }

    // SLUICE_SNAPSHOT: draw once into a picture and quit (the screenshots and the tests)
    Component.onDestruction: {}
    Timer {
        interval: 100; running: mixer.snapshot !== "" && mixer.snapshot_view !== ""; repeat: false
        onTriggered: {
            var v = mixer.snapshot_view, mic = win.micChannel
            if (v === "effects" && mic) win.openEffects(mic)
            else if (v === "settings") settingsWindow.show()
            else if (v === "onair") onAirPanel.open()
            else if (v === "inputs" && mic) dialogs.openInputs(mic)
            else if (v === "apps") dialogs.openApps(win.channels.find(function(c) { return c.id === "music" }) || win.channels[1])
            else if (v === "add") dialogs.openAdd()
            else if (v === "tour") tour.visible = true
            else if (v === "uninstall") uninstallDialog.start()
            else if (v === "appsetup") appSetup.start()
            else if (v === "measure" && mic) { win.openEffects(mic); effectsWindow.measure("room", mic) }
            else if (v === "setup") { textDialog.title = "Setup check"; textDialog.notes = "```\nOK   PipeWire: running\n```"; textDialog.open() }
        }
    }
    // SLUICE_SNAPSHOT_VIEW=readouts: all sixteen dial readouts at once, so the drawing test runs every style
    Loader {
        id: readoutGallery
        active: mixer.snapshot_view === "readouts"
        anchors.fill: parent
        z: 100
        sourceComponent: ReadoutGallery {}
    }
    Timer {
        interval: 900; running: mixer.snapshot !== ""; repeat: false
        onTriggered: {
            // SLUICE_SNAPSHOT_VIEW: another part instead (effects, settings, onair, tour, inputs, apps)
            var view = mixer.snapshot_view
            var target = shell
            if (view === "effects" || view === "measure") target = effectsWindow.picture
            else if (view === "settings") target = settingsWindow.picture
            else if (view === "readouts" && readoutGallery.item) target = readoutGallery.item
            target.grabToImage(function(result) { result.saveToFile(mixer.snapshot); Qt.quit() })
        }
    }
}
