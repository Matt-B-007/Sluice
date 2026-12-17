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
    readonly property string snapView: mixer.snapshot_view.split("@")[0]
    minimumWidth: 1000; minimumHeight: 640
    visible: !mixer.minimized
    title: "Sluice"
    color: Theme.bg

    Mixer { id: theMixer }
    property alias mixer: theMixer
    readonly property var settings: mixer.state ? JSON.parse(mixer.state) : ({})
    readonly property var channels: settings.channels || []
    readonly property var mixes: (settings.mixes || []).filter(function(m) { return m.id === "monitor" || m.id === "stream" })
    // The cards and the outputs are made from these names, which change only when a channel or a mix is added, removed or
    // moved (0.15.0-beta.20). They were made from the settings themselves, so every change (a
    // level, a mute) made them all again: a dial being dragged was destroyed after its first step and the drag stopped.
    property var channelIds: []
    property var mixIds: []
    function sameList(a, b) { return a.length === b.length && a.every(function(x, i) { return x === b[i] }) }
    // (0.15.0-beta.29) read the new settings themselves: when settings changes, `channels` and `mixes` above may not have
    // caught up yet, so an added channel got no card until a restart and a removed one left a card behind
    function syncLists() {
        var s = settings
        var c = (s.channels || []).map(function(x) { return x.id })
        var m = (s.mixes || []).filter(function(x) { return x.id === "monitor" || x.id === "stream" }).map(function(x) { return x.id })
        if (!sameList(c, channelIds)) channelIds = c
        if (!sameList(m, mixIds)) mixIds = m
    }
    onSettingsChanged: syncLists()
    // (while a channel or mix is being added or taken away its card can briefly have no settings: an empty one, not an error)
    function channelById(id) { return channels.find(function(x) { return x.id === id }) || ({ id: id, label: "", levels: {}, mutes: {}, effects: [], apps: [], devices: [] }) }
    function mixById(id) { return mixes.find(function(x) { return x.id === id }) || ({ id: id }) }
    // your outputs and inputs, kept until they really change: the engine's numbers come many times a second, and lists made
    // from them each time remade the Headphones list and the inputs' checkboxes under the mouse (0.15.0-beta.20)
    property var sinkList: []
    property var sourceList: []
    property var appList: []
    // the programs installed, by key (0.15.0-beta.21: a channel's apps by their names, a Steam game by its title)
    property var appNames: ({})
    function loadAppNames() {
        var names = {}
        var list = mixer.demo ? [{ key: "steam:1086940", name: "Baldur's Gate 3" }] : JSON.parse(mixer.installed_apps(false) || "[]")
        for (var i = 0; i < list.length; i++) names[list[i].key] = list[i].name
        appNames = names
    }
    function keepDevices(live) {
        var k = JSON.stringify(live.sinks || []), q = JSON.stringify(live.sources || []), a = JSON.stringify(live.apps || [])
        if (k !== JSON.stringify(sinkList)) sinkList = live.sinks || []
        if (q !== JSON.stringify(sourceList)) sourceList = live.sources || []
        if (a !== JSON.stringify(appList)) appList = live.apps || []
    }
    // the demo's devices, with names as long as real ones (the inputs dialog ran past its edge with a real Elgato's names)
    readonly property var demoDevices: ({
        sinks: [["alsa_output.usb-Elgato_Systems_Elgato_Wave_XLR_Pro.analog-stereo", "Elgato Wave XLR Pro Analog Stereo"],
                ["alsa_output.pci-0000_0b_00.4.analog-stereo", "Family 17h/19h/1ah HD Audio Controller Analog Stereo"],
                ["bluez_output.AC_80_0A_12_34_56.1", "Sony WH-1000XM5 Wireless Noise Cancelling Headphones"]],
        sources: [["alsa_input.usb-Elgato_Systems_Elgato_Wave_XLR_Pro.multichannel-input", "Elgato Wave XLR Pro Multichannel Input"],
                  ["alsa_input.usb-046d_HD_Pro_Webcam_C920.analog-stereo", "HD Pro Webcam C920 Analog Stereo"],
                  ["alsa_output.usb-Elgato_Systems_Elgato_Wave_XLR_Pro.analog-stereo.monitor", "What Elgato Wave XLR Pro Analog Stereo plays"],
                  ["alsa_output.pci-0000_0b_00.4.analog-stereo.monitor", "What Family 17h/19h/1ah HD Audio Controller Analog Stereo plays"]],
        apps: [["spotify", "Spotify"], ["vlc", "VLC media player (LibVLC 3.0.24)"], ["chrome", "Google Chrome"], ["steam_app_1086940", "Baldur's Gate 3 (Vulkan) — steam_app_1086940"]] })
    readonly property var micChannel: channels.find(function(c) { return (c.devices || []).length > 0 }) || null
    Binding { target: Theme; property: "look"; value: mixer.look }
    Binding { target: Theme; property: "glass"; value: mixer.glass }
    Binding { target: Theme; property: "dataDir"; value: mixer.data_dir }
    Binding { target: Theme; property: "textSize"; value: win.settings.text_size || "normal" }
    Binding { target: Theme; property: "reduce"; value: !!win.settings.reduce_effects }
    Binding { target: Theme; property: "accentKey"; value: win.settings.accent || "plasma" }
    readonly property bool micMuted: !!win.engineLive.mic_muted
    function edit(op, args) { return mixer.edit(op, JSON.stringify(args)) }

    // Ctrl+M: mute or unmute your microphone (as in the Python window)
    Shortcut { sequence: "Ctrl+M"; context: Qt.ApplicationShortcut; onActivated: mixer.set_mic_muted(!mixer.mic_muted()) }
    Shortcut { sequence: "Ctrl+,"; onActivated: win.openSettings("") }
    Shortcut { sequence: "Ctrl+H"; onActivated: win.toggleHear() }
    Shortcut { sequence: "Ctrl+Shift+G"; onActivated: win.say(mixer.mark_glitch()) }
    Shortcut { sequence: "F11"; onActivated: win.toggleFullScreen() }
    Shortcut { sequence: "F1"; onActivated: win.showShortcuts() }
    Shortcut { sequence: "Ctrl+Shift+O"; onActivated: win.toggleOnAir() }
    // how many apps in Set up your apps need something (a card that is not right, or a problem it lists), every ten seconds
    // while the window shows (0.15.0-beta.24: for the count on Set up apps)
    property int appsAttention: 0
    function countAttention() {
        var a = JSON.parse(mixer.app_setup() || "{}")
        appsAttention = (a.problems || []).length + (a.cards || []).filter(function(c) { return c.status && c.status.ok === false }).length
    }
    Timer { interval: 10000; repeat: true; running: win.visible && win.visibility !== Window.Minimized; triggeredOnStart: true; onTriggered: win.countAttention() }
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
            "| Meta+Shift+O | The On Air panel, from anywhere |\n| Ctrl+Shift+O | The On Air panel |\n\n" +
            "On a dial: drag up or down, one notch of the mouse wheel or an arrow key is 1% (Shift+arrow: 0.1 dB); Home or a double-click puts it back to 100%; Enter or a right-click lets you type a level (\"-6\" in dB, \"80%\")."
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

    // the sound now: the engine's levels (below), or in the demo some movement, as the screenshots have
    property var levels: ({})
    property real phase: 0
    readonly property var demoSound: ({ game: 0.7, chat: 0.45, music: 0.55, browser: 0.3, mic: 0.6, system: 0.1, desktop: 0.35 })
    // something on screen shows the sound: the window (desktop widgets went in 0.15.0-beta.29)
    readonly property bool showingSound: win.visible && win.visibility !== Window.Minimized
    Timer {
        interval: Theme.frameMs; repeat: true; running: mixer.demo && mixer.snapshot === "" && win.showingSound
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
    Component.onCompleted: {
        syncLists()
        loadAppNames()
        readUpdate()
        mixer.start_pulse()
        if (mixer.demo) { levels = demoLevels(0.6); keepDevices(demoDevices) }
        // (the drawing test: SLUICE_SNAPSHOT_VIEW=view@WIDTHxHEIGHT draws the window at that size, to find what does not fit)
        var at = mixer.snapshot_view.split("@")[1]
        if (at) { var wh = at.split("x"); win.width = parseInt(wh[0]); win.height = parseInt(wh[1]) }
    }

    Item {   // everything in the window (a snapshot is taken of this)
    id: shell
    anchors.fill: parent
    Backdrop { id: theBackdrop; anchors.fill: parent; mixer: theMixer; wallpaper: mixer.wallpaper; picture: win.settings.wallpaper_picture || "" }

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
            onOpenSettings: win.openSettings("")
            onOpenHelp: function(from) { var h = lazy(helpLoader); h.hearing = mixer.hear_broadcast(); h.open() }
            onOpenOnAir: function(from) { lazy(onAirLoader).open() }
            update: win.update
            onUpdateClicked: win.openSettings("settings-updates")
            onDemoClicked: demoDialog.open()
            onOpenApps: win.act("apps")
            appsAttention: win.appsAttention
            healthy: mixer.demo || !!win.engineLive.running
            healthText: mixer.demo ? "All good" : (win.engineLive.running ? (!win.engineLive.health || win.engineLive.health.state === "ok" ? "All good" : win.engineLive.health.title) : (win.engineLive.status || "Starting"))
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
                            text: Theme.cased(win.micMuted ? "Muted" : (win.micChannel && (win.micChannel.mutes || {}).stream ? "Not on stream" : "Live on stream"))
                            color: Theme.text; font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily
                            font.pixelSize: Theme.px(Theme.clean ? 26 : 24); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 3
                            fontSizeMode: Text.HorizontalFit; minimumPixelSize: 14
                        }
                        Text { width: parent.width; wrapMode: Text.WordWrap; text: (win.micChannel && win.micChannel.mutes && !win.micChannel.mutes.monitor ? "You hear yourself in Listen" : "You don't hear yourself") + " · Ctrl+M to " + (win.micMuted ? "unmute" : "mute"); color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)}
                        Row {
                        spacing: 6
                        HudButton {
                            id: micDevice
                            height: 30
                            // (never wider than the panel: a long name ends in "…" and shows whole when you point at it, 0.15.0-beta.21;
                            // "ELGATO WAVE XLR PRO MULTICHANNEL INPUT" ran under the voice chain)
                            width: Math.min(implicitWidth, parent.parent.width - 40)
                            ToolTip.visible: hovered && width < implicitWidth
                            ToolTip.text: text.replace(" ▾", "")
                            ToolTip.delay: 400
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
                // the crackles, the delay and the quality, really measured (0.15.0-beta.19: beta.16 to 18 showed fixed numbers),
                // the last ten minutes as a strip, and the delay to change right here (it was in Settings)
                readonly property var h: mixer.demo
                    ? ({ state: "ok", title: "Audio healthy", delay: "11 ms", quality: "48 kHz", total: 0, ours: 0, minute: 0, last: null, bars: [], offer: null, frames: 512, choices: [[256, "5 ms"], [512, "11 ms"], [1024, "21 ms"], [2048, "43 ms"]] })
                    : (win.engineLive.health || ({ state: "ok", title: win.engineLive.status || "Starting", delay: "–", quality: "–", total: 0, bars: [], choices: [] }))
                readonly property color stateColor: h.state === "bad" ? Theme.mute : h.state === "crackle" ? Theme.warn : Theme.live
                Column {
                    spacing: 7
                    width: parent.width
                    Text { text: Theme.clean ? "Audio health" : "// AUDIO HEALTH"; color: Theme.clean ? Theme.text : Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(Theme.clean ? 13 : 11); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2 }
                    Text {
                        text: Theme.cased(healthPanel.h.title || "Audio healthy")
                        color: healthPanel.h.state === "ok" ? Theme.text : healthPanel.stateColor
                        font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily; font.pixelSize: Theme.px(20); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2
                        width: parent.width; elide: Text.ElideRight
                    }
                    Row {
                        width: parent.width
                        Repeater {
                            // (a fixed list, with the numbers bound inside: a list made from the numbers was made again many times
                            // a second, with the Delay button in it, 0.15.0-beta.20)
                            model: ["delay", "quality", "crackles"]
                            Item {
                                required property string modelData
                                readonly property var entry: modelData === "delay" ? [healthPanel.h.delay, "Delay ›", "delay"] : modelData === "quality" ? [healthPanel.h.quality, "Quality", ""] : [String(healthPanel.h.total || 0), "Crackles", "crackles"]
                                width: parent.width / 3; height: 40
                                Rectangle {
                                    anchors.fill: parent; radius: 8
                                    visible: entry[2] === "delay" && delayMouse.containsMouse
                                    color: Qt.rgba(1, 1, 1, 0.06)
                                }
                                Column {
                                    anchors.centerIn: parent
                                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: entry[0]; color: entry[2] === "crackles" && healthPanel.h.state !== "ok" ? healthPanel.stateColor : Theme.text; font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily; font.pixelSize: Theme.px(17); font.weight: Font.DemiBold }
                                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: Theme.cased(entry[1]); color: entry[2] === "delay" ? Theme.listenText : Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(10) }
                                }
                                MouseArea {
                                    id: delayMouse
                                    anchors.fill: parent
                                    enabled: entry[2] === "delay" && !mixer.demo
                                    hoverEnabled: true
                                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                    // (0.15.0-beta.29: the delay is chosen in one place, Settings › Sound)
                                    onClicked: win.openSettings("settings-sound")
                                }
                                Accessible.role: entry[2] === "delay" ? Accessible.Button : Accessible.StaticText
                                Accessible.name: entry[1].replace(" ›", "") + ": " + entry[0]
                            }
                        }
                    }
                    // the last ten minutes: one bar per ten seconds, coloured where it crackled
                    Row {
                        id: strip
                        width: parent.width; height: 12
                        spacing: 1
                        Repeater {
                            model: 60
                            Rectangle {
                                required property int index
                                readonly property int n: (healthPanel.h.bars || [])[index] || 0
                                width: (strip.width - 59) / 60; height: n > 0 ? strip.height : 3
                                anchors.bottom: parent ? parent.bottom : undefined
                                radius: 1
                                color: n >= 8 ? Theme.mute : n > 0 ? Theme.warn : Theme.segOff
                            }
                        }
                        Accessible.role: Accessible.StaticText
                        Accessible.name: "The last ten minutes: " + (healthPanel.h.minute || 0) + " crackles in the last minute"
                    }
                    Item {
                        width: parent.width; height: 26
                        Text {
                            anchors.left: parent.left; anchors.right: fix.visible ? fix.left : parent.right; anchors.rightMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            text: healthPanel.h.last ? "Last crackle " + healthPanel.h.last + ((healthPanel.h.ours || 0) > 0 ? " · " + healthPanel.h.ours + " while Sluice ran late" : "") : "No crackles since Sluice started"
                            color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                            elide: Text.ElideRight
                        }
                        HudButton {
                            id: fix
                            anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                            height: 26
                            visible: !!healthPanel.h.offer && healthPanel.h.offer > (healthPanel.h.frames || 0)
                            tone: healthPanel.stateColor
                            text: "Fix: " + (healthPanel.h.offer_delay || "")
                            onClicked: mixer.choose_setting("buffer_frames", JSON.stringify(healthPanel.h.offer))
                            Accessible.name: "Raise the delay to " + (healthPanel.h.offer_delay || "") + " for fewer crackles"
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
                    model: win.channelIds
                    delegate: ChannelCard {
                        required property string modelData
                        channel: win.channelById(modelData)
                        sourceList: win.sourceList
                        appNames: win.appNames
                        width: (grid.width - (grid.columns - 1) * grid.spacing) / grid.columns
                        levels: win.levels[modelData] || ({})
                        mixer: theMixer
                        backdrop: theBackdrop
                        onEffectsRequested: win.openEffects(channel)
                        onMenuRequested: function(from) { cardMenu.channel = channel; cardMenu.popup(from, 0, from.height) }
                        onWhatRequested: dialogs.openWhat(channel)
                        onRenameRequested: dialogs.openRename(channel)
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
                model: win.mixIds
                OutputBlock {
                    required property string modelData
                    mix: win.mixById(modelData)
                    width: outputs.width
                    mixer: theMixer
                    backdrop: theBackdrop
                    sinks: win.sinkList
                    live: mixer.demo ? 0.6 : (win.levels.__mixes && win.levels.__mixes[modelData] !== undefined && win.levels.__mixes[modelData] > -60 ? Theme.dbToPos(win.levels.__mixes[modelData]) : 0)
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
    // (0.15.0-beta.23) The side windows and dialogs below are made the first time they are needed, not when Sluice starts:
    // most are never opened in a session, and together they were about a fifth of Sluice's own memory (10 MB).
    // lazy(loader) makes one if it is not made yet and gives it; shown(loader) says whether it is open without making it.
    function lazy(l) { l.active = true; return l.item }
    // Settings, on one of its pages, brought to the front (0.15.0-beta.29: an open Settings window stayed behind the
    // main one, and the update button opened Settings without going to Updates)
    readonly property var settingsPages: ["settings", "settings-sound", "settings-desktop", "settings-updates", "settings-yours"]
    function openSettings(page) {
        var sw = lazy(settingsLoader)
        if (page) sw.section = Math.max(0, settingsPages.indexOf(page))
        sw.show(); sw.raise(); sw.requestActivate()
    }
    function shown(l) { return l.item !== null && l.item.visible }
    Loader {
        id: settingsLoader; active: false
        sourceComponent: Component {
            SettingsWindow {
                mixer: theMixer; settings: win.settings; update: win.update
                onAction: function(what) { win.act(what) }
            }
        }
    }
    Loader { id: helpLoader; active: false; sourceComponent: Component { HelpPanel { parent: shell; onChosen: function(what) { win.act(what) } } } }
    // A notice at the bottom of the window (0.15.0-beta.21): a voice app Sluice switched to Sluice: Mic, with Undo, and what
    // OBS records twice, with the way to fix it. Each is said once; it goes after half a minute or with ×.
    property real movesSeen: -1
    property var noticesSeen: []
    function noticeLive(l) {
        var total = l.moves_total || 0
        if (movesSeen >= 0 && total > movesSeen) {
            var fresh = (l.moves || []).slice(0, total - movesSeen).filter(function(m) { return m[1] === "mic" })
            if (fresh.length) notice.show(fresh[0][0] + " now uses Sluice: Mic, so it gets your effects and your mute.", "Undo", fresh[0][0])
        }
        movesSeen = total
        var newNotices = (l.notices || []).filter(function(n) { return noticesSeen.indexOf(n) < 0 })
        if (newNotices.length) notice.show(newNotices[0], "Set up your apps", "")
        noticesSeen = l.notices || []
        if (!newNotices.length) askAboutDesktop(l.apps || [])
    }
    // (0.15.0-beta.29) a program that starts to play on Desktop, on no channel of its own: asked once, at the bottom of the
    // window, which channel it belongs on. Sluice's own sound, OBS and voice apps (which use Sluice: Mic) are not asked about.
    function onAChannel(key, name) {
        var k = key.toLowerCase(), n = (name || "").toLowerCase()
        return win.channels.some(function(c) { return (c.apps || []).some(function(a) { a = a.toLowerCase(); return a === k || a === n }) })
    }
    function askAboutDesktop(apps) {
        if (notice.visible || mixer.snapshot !== "") return
        var seen = win.settings.hints_seen || []
        var skip = ["obs", "sluice", "discord", "zoom", "teams", "skype", "mumble", "teamspeak", "slack", "webcord", "vesktop"]
        var fresh = apps.find(function(a) {
            var k = (a[0] || "").toLowerCase()
            return k && skip.every(function(w) { return k.indexOf(w) < 0 }) && seen.indexOf("desktop-app:" + k) < 0 && !win.onAChannel(a[0], a[1])
        })
        if (!fresh) return
        mixer.edit("mark_seen", JSON.stringify(["desktop-app:" + fresh[0].toLowerCase()]))
        notice.show(fresh[1] + " is playing on Desktop. Put it on a channel of its own?", "Choose a channel…", fresh[0])
    }
    // (0.15.0-beta.29) talking while your microphone is muted: said once each time it is muted, after 1.5 s of voice
    property real talkingSince: 0
    property bool toldMuted: false
    function watchMutedTalk(inDb) {
        if (!win.micMuted || inDb === undefined) { talkingSince = 0; toldMuted = false; return }
        if (inDb > -30) {
            if (!talkingSince) talkingSince = Date.now()
            else if (!toldMuted && Date.now() - talkingSince > 1500) {
                toldMuted = true
                var words = "You're talking, but your microphone is muted."
                if (win.visible && win.visibility !== Window.Minimized) notice.show(words, "Unmute", "")
                else if (tray.up) tray.item.tell("Sluice", words + " Ctrl+M or the tray's menu unmutes it.")
            }
        } else if (inDb < -45) talkingSince = 0
    }
    Rectangle {
        id: notice
        parent: shell
        z: 50
        property string action: ""
        property string app: ""
        property alias text: noticeText.text
        function show(words, act, who) { text = words; action = act; app = who; visible = true; noticeTimer.restart() }
        visible: false
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom; anchors.bottomMargin: 24
        width: Math.min(parent.width - 48, 760); height: Math.max(52, noticeText.implicitHeight + 24)
        radius: Theme.clean ? 14 : 0
        color: Theme.clean ? "#2a2d35" : "#0e1218"
        border.color: Theme.clean ? Theme.edgeHi : Theme.accent
        Accessible.role: Accessible.AlertMessage
        Accessible.name: text
        Text {
            id: noticeText
            anchors.left: parent.left; anchors.leftMargin: 18
            anchors.right: noticeButton.left; anchors.rightMargin: 12
            anchors.verticalCenter: parent.verticalCenter
            wrapMode: Text.WordWrap
            color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        }
        HudButton {
            id: noticeButton
            anchors.right: noticeClose.left; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter
            text: notice.action
            onClicked: {
                if (notice.action === "Undo") {
                    var skip = (win.settings.mic_auto_skip || []).slice()
                    var key = notice.app.toLowerCase()
                    if (skip.indexOf(key) < 0) skip.push(key)
                    mixer.choose_setting("mic_auto_skip", JSON.stringify(skip))
                } else if (notice.action === "Unmute") mixer.set_mic_muted(false)
                else if (notice.action === "Choose a channel…") { noticeChannels.app = notice.app; noticeChannels.popup(noticeButton, 0, -noticeChannels.implicitHeight); return }
                else win.act("apps")
                notice.visible = false
            }
        }
        SluiceMenu {
            id: noticeChannels
            property string app: ""
            Repeater {
                model: win.channels.filter(function(c) { return c.id !== "desktop" && (c.devices || []).length === 0 })
                SluiceMenuItem {
                    required property var modelData
                    text: "Put on " + modelData.label
                    onTriggered: { win.edit("assign_app", [noticeChannels.app, modelData.id]); notice.visible = false }
                }
            }
        }
        HudButton { id: noticeClose; text: "×"; width: 32; anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; onClicked: notice.visible = false; Accessible.name: "Close the notice" }
        Timer { id: noticeTimer; interval: 30000; onTriggered: notice.visible = false }
    }
    // what Help and Settings ask for (0.15.0-beta.19: they were all in the Help menu)
    function act(what) {
        if (what === "apps") lazy(appSetupLoader).start()
        else if (what === "tour") { tour.step = 0; tour.visible = true }
        else if (what === "whatsnew") { var w = lazy(whatsNewLoader); w.notes = mixer.whats_new(); w.open() }
        else if (what === "shortcuts") win.showShortcuts()
        else if (what === "check") { textDialog.title = "Setup check"; textDialog.notes = win.setupText(mixer.cli(JSON.stringify(["--diagnose"]))); textDialog.open() }
        else if (what === "glitch") win.say(mixer.mark_glitch())
        else if (what === "report") lazy(reportLoader).start()
        else if (what === "hear") win.toggleHear()
        else if (what === "onair") lazy(onAirLoader).open()
        else if (what === "about") win.showAbout()
        else if (what === "project") Qt.openUrlExternally("https://github.com/Matt-B-007/Sluice")
        else if (what === "discord") Qt.openUrlExternally("https://discord.gg/awDvJ5Vj2S")
        else if (what === "uninstall") { win.raiseWindow(); lazy(uninstallLoader).start() }
    }
    // The setup check (sluice --diagnose), to read in the window (0.15.0-beta.29: it was the terminal's text in a box that
    // did not wrap): a mark and the line for each check, what needs doing first, and a command only as a thing to copy.
    function setupText(raw) {
        var bad = [], good = [], other = [], end = ""
        raw.split("\n").forEach(function(l) {
            var m = /^(OK|FAIL|MISS|--)\s+(.*)$/.exec(l)
            if (!m) { if (l.trim()) end = l.trim(); return }
            var parts = m[2].split(/: (.*)/), name = parts[0], said = parts[1] || ""
            // (a command to type is shown as one, so it can be copied, and it may break anywhere when it is long)
            said = said.replace(/(sudo [^;.]+|systemctl [^;.]+|sluice --[a-z-]+)/g, "`$1`")
            var line = "**" + name + "**: " + said
            if (m[1] === "FAIL" || m[1] === "MISS") bad.push("- ✗ " + line)
            else if (m[1] === "OK") good.push("- ✓ " + line)
            else other.push("- · " + line)
        })
        var out = bad.length ? "**Needs attention**\n\n" + bad.join("\n") + "\n\n" : "**Everything Sluice needs is here.**\n\n"
        out += good.join("\n") + (other.length ? "\n" + other.join("\n") : "")
        if (bad.length) out += "\n\nA command in `this style` goes in a terminal (Konsole, GNOME Terminal…): select it, copy, paste, and press Enter."
        return out
    }
    function raiseWindow() { win.show(); win.raise(); win.requestActivate() }
    // (0.15.0-beta.29: the one-time notice about VST3 plugins taken off went; the tour and What's new are the only
    // things said once. The bug report still lists plugins taken off.)
    function sourceName(name) {
        var list = win.sourceList
        for (var i = 0; i < list.length; i++) if (list[i][0] === name) return list[i][1]
        return name
    }
    property string effectsChannel: ""
    function openEffects(channel) { effectsChannel = channel.id; var e = lazy(effectsLoader); e.show(); e.raise() }
    function toggleOnAir() { if (shown(onAirLoader)) onAirLoader.item.close(); else lazy(onAirLoader).open() }
    Loader {
        id: effectsLoader; active: false
        sourceComponent: Component {
            EffectsWindow {
                mixer: theMixer
                channel: win.channels.find(function(c) { return c.id === win.effectsChannel }) || null
                activity: win.engineLive.activity || ({})
            }
        }
    }
    ChannelDialogs { id: dialogs; parent: shell; anchors.fill: parent; mixer: theMixer; live: win.engineLive; sources: win.sourceList; apps: win.appList; channels: win.channels }
    // a channel's ⋯ menu (0.15.0-beta.29: three lines; it had seven. Effects is the card's FX button; a click on what
    // plays on the card opens What plays here, and a double-click on its name opens Name and colour)
    SluiceMenu {
        id: cardMenu
        property var channel: null
        SluiceMenuItem { text: "Name and colour…"; onTriggered: dialogs.openRename(cardMenu.channel) }
        SluiceMenuItem { text: "What plays here…"; onTriggered: dialogs.openWhat(cardMenu.channel) }
        MenuSeparator {}
        SluiceMenuItem { text: cardMenu.channel && cardMenu.channel.id === "desktop" ? "Desktop cannot be removed" : "Remove channel…"; enabled: !!cardMenu.channel && cardMenu.channel.id !== "desktop"; onTriggered: dialogs.openRemove(cardMenu.channel) }
    }
    Loader { id: onAirLoader; active: false; sourceComponent: Component { OnAirPanel { parent: shell; mixer: theMixer; settings: win.settings; live: win.engineLive; onHearChanged: function(on) { mixer.set_hear_broadcast(on) } } } }
    Tour {
        id: tour
        parent: shell
        anchors.fill: parent
        z: 90
        mixer: theMixer
        targets: [cards, youBand, outputs]
        visible: mixer.snapshot === "" && (win.settings.hints_seen || []).indexOf("firstrun") < 0
    }
    Loader { id: whatsNewLoader; active: false; sourceComponent: Component { WhatsNew { parent: shell; mixer: theMixer } } }
    TextDialog { id: textDialog; parent: shell }
    // what the "Demo mode" button says (0.15.0-beta.29: it did nothing when clicked)
    SluiceDialog {
        id: demoDialog; parent: shell
        title: mixer.problem !== "" ? "Your settings could not be read" : "This is the demo"
        dialogWidth: 460
        Text {
            width: parent.width; wrapMode: Text.WordWrap
            text: mixer.problem !== "" ? mixer.problem + "\n\nReset writes fresh settings and keeps the damaged file aside; then quit Sluice and open it again."
                                       : "You're looking at Sluice's demo mixer: nothing you change is saved and no sound is moved. Open Sluice from your apps menu to use your own mixer."
            color: Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        }
        buttons: [
            HudButton { text: "Close"; onClicked: demoDialog.close() },
            HudButton { visible: mixer.problem !== ""; text: "Reset"; tone: Theme.listen; onClicked: { textDialog.title = "Reset"; textDialog.notes = mixer.reset_settings(); demoDialog.close(); textDialog.open() } }
        ]
    }
    Loader { id: uninstallLoader; active: false; sourceComponent: Component { UninstallDialog { parent: shell; mixer: theMixer } } }
    Loader { id: appSetupLoader; active: false; sourceComponent: Component { AppSetupDialog { parent: shell; mixer: theMixer; channels: win.channels; settings: win.settings } } }
    Loader { id: reportLoader; active: false; sourceComponent: Component { ReportDialog { parent: shell; mixer: theMixer } } }

    // updates: checked once a day at start (Settings › Updates), shown as a pill in the top bar
    property var update: ({})
    // (0.15.0-beta.22: told when there is news, not asked twice a second)
    function readUpdate() { var t = mixer.update_state(); if (t) win.update = JSON.parse(t) }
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
            // the dot: red while it breaks up, amber for crackles or a problem, blue for an update (0.15.0-beta.19: crackles
            // and updates showed nothing)
            item.dot = Qt.binding(function() {
                var h = win.engineLive.health || {}
                if (h.state === "bad") return "problem"
                if (h.state === "crackle" || (win.engineLive.errors || []).length) return "warning"
                return ""
            })
            item.tooltip = Qt.binding(function() { return "Sluice: " + (win.micMuted ? "microphone muted" : "microphone live") })
            item.toggleWindow.connect(function() { if (win.visible) win.hide(); else { win.show(); win.raise(); win.requestActivate() } })
            item.openOnAir.connect(function() { win.show(); lazy(onAirLoader).open() })
            item.quitSluice.connect(function() { win.quitting = true; Qt.quit() })
        }
    }
    property bool quitting: false
    // --minimized (login): to the tray when you chose to keep Sluice there and a tray is shown, otherwise to the taskbar
    Timer {
        interval: 1500; running: mixer.minimized; repeat: false
        onTriggered: if (!(tray.up && (win.settings.close_action || "tray") !== "quit")) win.showMinimized()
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
                var notes = mixer.whats_new()
                if (notes) { var w = lazy(whatsNewLoader); w.notes = notes; w.open() }
            } else if (!mixer.demo && seen === "") {
                mixer.edit("set_notified_version", JSON.stringify([mixer.version]))
            }
        }
    }

    // The control socket (sluice ctl, Stream Deck buttons: answered in the mixer; "show" raises the window, "on-air" opens On
    // Air), a signal (logout, kill, Ctrl+C) or SLUICE_QUIT_AFTER (quit as if closed: the engine gives back what it changed)
    // and the updater's news. The mixer's pulse says when; these were three timers asking 27 times a second (0.15.0-beta.22).
    Connections {
        target: mixer
        function onControl_asked(asked) {
            if (asked.indexOf("show") >= 0) { win.show(); win.raise(); win.requestActivate() }
            if (asked.indexOf("on-air") >= 0) win.toggleOnAir()
        }
        function onQuit_asked() { Qt.quit() }
        function onUpdate_changed() { win.readUpdate() }
    }

    // the engine's levels, 20 times a second (the demo has its own movement)
    property var engineLive: ({})
    Timer {
        // as often as Smoothness says while something shows the sound; four times a second while Sluice is only in the tray
        // (the tray's talking light and Audio health still follow it) (0.15.0-beta.19)
        interval: win.showingSound ? Theme.frameMs : 250
        repeat: true; running: !mixer.demo
        onTriggered: {
            var text = mixer.live()
            if (!text) return
            var l = JSON.parse(text)
            win.engineLive = l
            win.keepDevices(l)
            win.noticeLive(l)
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
            win.watchMutedTalk(out.__in)
            out.__mixes = l.mixes || {}
            win.levels = out
        }
    }

    // SLUICE_SNAPSHOT: draw once into a picture and quit (the screenshots and the tests)
    Component.onDestruction: {}
    Timer {
        interval: 100; running: mixer.snapshot !== "" && win.snapView !== ""; repeat: false
        onTriggered: {
            var v = win.snapView, mic = win.micChannel
            if (v === "effects" && mic) {
                win.openEffects(mic)
                // (with a size given, the effects window is drawn at its smallest)
                if (mixer.snapshot_view.indexOf("@") >= 0) { var e = lazy(effectsLoader); e.width = e.minimumWidth; e.height = e.minimumHeight }
            }
            else if (v.indexOf("settings") === 0) win.openSettings(v)
            else if (v === "onair") lazy(onAirLoader).open()
            else if (v === "help") lazy(helpLoader).open()
            else if (v === "notice") notice.show("Discord now uses Sluice: Mic, so it gets your effects and your mute.", "Undo", "Discord")
            else if (v === "inputs" && mic) dialogs.openInputs(mic)
            else if (v === "apps") dialogs.openApps(win.channels.find(function(c) { return c.id === "music" }) || win.channels[1])
            else if (v === "add") dialogs.openAdd()
            // a channel's ⋯ menu, open (0.15.0-beta.28: its words were drawn as symbols on a computer with Inter installed)
            else if (v === "menu") { cardMenu.channel = win.channels.find(function(c) { return c.id === "chat" }) || win.channels[1]; cardMenu.popup(shell, shell.width / 2, 120) }
            else if (v === "tour") tour.visible = true
            else if (v === "uninstall") lazy(uninstallLoader).start()
            else if (v === "appsetup") lazy(appSetupLoader).start()
            else if (v === "measure" && mic) { win.openEffects(mic); effectsLoader.item.measure("room", mic) }
            else if (v === "setup") { textDialog.title = "Setup check"; textDialog.notes = win.setupText("OK   PipeWire: running\nFAIL WirePlumber: not running or not installed (it connects apps to devices). To install: sudo pacman -S --needed wireplumber; then: systemctl --user enable --now wireplumber\n--   Sound card inputs: none"); textDialog.open() }
        }
    }
    Timer {
        interval: 900; running: mixer.snapshot !== ""; repeat: false
        onTriggered: {
            // SLUICE_SNAPSHOT_VIEW: another part instead (effects, settings, onair, tour, inputs, apps)
            var view = win.snapView
            var target = shell
            if (view === "effects" || view === "measure") target = lazy(effectsLoader).picture
            else if (view.indexOf("settings") === 0) target = lazy(settingsLoader).picture
            else if (view === "menu") target = cardMenu.contentItem.parent   // (the menu itself, with its background: it draws above the window, not in it)
            target.grabToImage(function(result) { result.saveToFile(mixer.snapshot); Qt.quit() })
        }
    }
}
