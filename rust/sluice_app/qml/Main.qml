// SPDX-License-Identifier: GPL-3.0-or-later
// Sluice's window (0.16.0-beta.1: one look, two tabs). Mixer: the mic card on the left (with the voice), the channels'
// cards in the middle, Output on the right; System: Audio health and every setting. A status line at the bottom.
// The window adapts: full from 1100 pixels wide, compact (smaller cards) from 760, and a strip of rows below that.
import QtQuick
import QtQuick.Controls
import QtQuick.Window
import Sluice

ApplicationWindow {
    id: win
    palette.window: Theme.bg
    palette.windowText: Theme.text
    palette.base: Theme.surface
    palette.alternateBase: Theme.surfaceHi
    palette.text: Theme.text
    palette.button: Theme.surfaceHi
    palette.buttonText: Theme.text
    palette.highlight: Theme.stream
    palette.highlightedText: Theme.bg
    palette.mid: Theme.edgeHi
    palette.dark: Theme.edge
    palette.light: Theme.surfaceHi
    palette.placeholderText: Theme.dim
    width: 1280; height: 720
    readonly property string snapView: mixer.snapshot_view.split("@")[0]
    minimumWidth: 300; minimumHeight: 480
    visible: !mixer.minimized
    title: "Sluice"
    color: Theme.bg

    Mixer { id: theMixer }
    property alias mixer: theMixer
    readonly property var settings: mixer.state ? JSON.parse(mixer.state) : ({})
    property int settingsTick: 0
    readonly property var channels: settings.channels || []
    readonly property var mixes: (settings.mixes || []).filter(function(m) { return m.id === "monitor" || m.id === "stream" })
    // The cards are made from these names, which change only when a channel is added, removed or moved (0.15.0-beta.20: a
    // card made again on every change lost a dial being dragged).
    property var channelIds: []
    function sameList(a, b) { return a.length === b.length && a.every(function(x, i) { return x === b[i] }) }
    function syncLists() {
        var c = (settings.channels || []).map(function(x) { return x.id })
        if (!sameList(c, channelIds)) channelIds = c
        settingsTick++
    }
    onSettingsChanged: syncLists()
    function channelById(id) { return channels.find(function(x) { return x.id === id }) || ({ id: id, label: "", levels: {}, mutes: {}, effects: [], apps: [], devices: [] }) }
    function mixById(id) { return mixes.find(function(x) { return x.id === id }) || ({ id: id }) }
    function mixLive(id) {
        if (mixer.demo) return id === "monitor" ? 0.62 + 0.1 * Math.sin(phase * 2) : 0.55 + 0.1 * Math.sin(phase * 2 + 1)
        var m = levels.__mixes || {}
        return m[id] !== undefined ? Theme.meterPos(m[id]) : 0
    }
    // outputs, inputs and apps, kept until they really change (0.15.0-beta.20)
    property var sinkList: []
    property var sourceList: []
    property var appList: []
    property var appNames: ({})
    function loadAppNames() {
        var names = {}
        var list = mixer.demo ? [{ key: "steam:1086940", name: "Baldur's Gate 3" }] : JSON.parse(mixer.installed_apps(false) || "[]")
        for (var i = 0; i < list.length; i++) names[list[i].key] = list[i].name
        appNames = names
    }
    function keepDevices(live) {
        if (JSON.stringify(live.sinks || []) !== JSON.stringify(sinkList)) sinkList = live.sinks || []
        if (JSON.stringify(live.sources || []) !== JSON.stringify(sourceList)) sourceList = live.sources || []
        if (JSON.stringify(live.apps || []) !== JSON.stringify(appList)) appList = live.apps || []
    }
    readonly property var demoDevices: ({
        sinks: [["alsa_output.usb-Elgato_Systems_Elgato_Wave_XLR_Pro.analog-stereo", "Elgato Wave XLR Pro Analog Stereo"],
                ["alsa_output.pci-0000_0b_00.4.analog-stereo", "Family 17h/19h/1ah HD Audio Controller Analog Stereo"],
                ["bluez_output.AC_80_0A_12_34_56.1", "Sony WH-1000XM5 Wireless Noise Cancelling Headphones"]],
        sources: [["alsa_input.usb-Elgato_Systems_Elgato_Wave_XLR_Pro.multichannel-input", "Elgato Wave XLR Pro Multichannel Input"],
                  ["alsa_input.usb-046d_HD_Pro_Webcam_C920.analog-stereo", "HD Pro Webcam C920 Analog Stereo"],
                  ["alsa_output.usb-Elgato_Systems_Elgato_Wave_XLR_Pro.analog-stereo.monitor", "What Elgato Wave XLR Pro Analog Stereo plays"]],
        apps: [["spotify", "Spotify"], ["vlc", "VLC media player (LibVLC 3.0.24)"], ["firefox", "Firefox"], ["steam_app_1086940", "Baldur's Gate 3 (Vulkan) — steam_app_1086940"]] })
    readonly property var micChannel: channels.find(function(c) { return (c.devices || []).length > 0 }) || null
    Binding { target: Theme; property: "dataDir"; value: mixer.data_dir }
    Binding { target: Theme; property: "textSize"; value: win.settings.text_size || "normal" }
    Binding { target: Theme; property: "reduce"; value: !!win.settings.reduce_effects }
    readonly property bool micMuted: mixer.demo ? demoMuted : !!win.engineLive.mic_muted
    property bool demoMuted: false
    function edit(op, args) { return mixer.edit(op, JSON.stringify(args)) }

    // the layout: full, compact or the strip; and the tab
    readonly property string layout: width >= 1100 ? "full" : width >= 760 ? "compact" : "strip"
    // the first column's width in a full window (0.16.0-beta.4: the mic card's, narrower when the cards must shrink)
    readonly property real leftCol: mixerPage ? mixerPage.micW : 384
    property int tab: 0
    property string selected: ""
    readonly property real margin: layout === "full" ? 32 : 24

    // keys (F1 lists them)
    Shortcut { sequence: "Ctrl+M"; context: Qt.ApplicationShortcut; onActivated: win.setMicMuted(!win.micMuted) }
    Shortcut { sequence: "Ctrl+,"; onActivated: win.tab = 1 }
    Shortcut { sequence: "Ctrl+H"; onActivated: win.toggleHear() }
    Shortcut { sequence: "Ctrl+Shift+G"; onActivated: win.say(mixer.mark_glitch()) }
    Shortcut { sequence: "F11"; onActivated: win.toggleFullScreen() }
    Shortcut { sequence: "F1"; onActivated: win.showShortcuts() }
    Shortcut { sequence: "Ctrl+Shift+O"; onActivated: win.toggleOnAir() }
    Shortcut { sequence: "Ctrl+Q"; onActivated: Qt.quit() }
    // M mutes the selected card in your headphones, Shift+M takes it off the stream
    Shortcut { sequence: "M"; enabled: win.selected !== "" && win.tab === 0; onActivated: { var c = win.channelById(win.selected); mixer.set_mute(c.id, "monitor", !(c.mutes && c.mutes.monitor)) } }
    Shortcut { sequence: "Shift+M"; enabled: win.selected !== "" && win.tab === 0; onActivated: { var c = win.channelById(win.selected); mixer.set_mute(c.id, "stream", !(c.mutes && c.mutes.stream)) } }
    // (0.16.0-beta.2) "!dialogs.visible" was never true (the dialogs' layer is always there), so Escape never closed
    // Advanced; an open dialog takes Escape itself before a window shortcut sees it
    Shortcut { sequence: "Escape"; enabled: advanced.visible; onActivated: win.closeAdvanced() }
    function setMicMuted(on) { if (mixer.demo) demoMuted = on; else mixer.set_mic_muted(on) }

    property int appsAttention: 0
    function countAttention() {
        if (mixer.demo) { appsAttention = 1; return }
        var a = JSON.parse(mixer.app_setup() || "{}")
        appsAttention = (a.problems || []).length + (a.cards || []).filter(function(c) { return c.status && c.status.ok === false }).length
    }
    Timer { interval: 10000; repeat: true; running: win.visible && win.visibility !== Window.Minimized; triggeredOnStart: true; onTriggered: win.countAttention() }
    readonly property int appsOnChannels: channels.reduce(function(n, c) { return n + (c.apps || []).length }, 0)

    property bool hearing: false
    function toggleHear() {
        var on = !mixer.hear_broadcast()
        mixer.set_hear_broadcast(on)
        hearing = on
        notice.show(on ? "Hear my stream: your headphones play what OBS gets. Ctrl+H to go back." : "Your headphones play your own mix again.", "", "", [])
    }
    function toggleFullScreen() { if (win.visibility === Window.FullScreen) win.showNormal(); else win.showFullScreen() }
    function say(text) { textDialog.title = "Sluice"; textDialog.plain = true; textDialog.notes = text; textDialog.open() }
    function showShortcuts() {
        textDialog.title = "Keyboard shortcuts"
        textDialog.plain = false; textDialog.notes = "| Keys | What they do |\n|---|---|\n| Ctrl+M | Mute or unmute your microphone |\n| M · Shift+M | The selected card: mute it in your headphones · take it off the stream |\n" +
            "| Tab | Move between the cards |\n| Ctrl+H | Hear my stream (your headphones play what OBS gets) |\n| Ctrl+, | The System tab |\n" +
            "| Ctrl+Shift+G | I heard a glitch (a mark in the log) |\n| F11 | Full screen |\n| F1 | These shortcuts |\n| Ctrl+Q | Quit |\n" +
            "| Meta+Shift+M | Mute my microphone, from anywhere (the desktop's shortcut; KDE: System Settings › Shortcuts › Sluice) |\n" +
            "| Meta+Shift+O · Ctrl+Shift+O | The On Air panel |\n\n" +
            "On a circle: drag up or down (linked, both move by the same amount); the mouse wheel or an arrow key is 1% (Shift: 5%); double-click the number to type a level (\"80\" or \"-6 dB\"); double-click a ring to put it back to 100%."
        textDialog.open()
    }
    function showAbout() {
        textDialog.title = "About Sluice"
        textDialog.plain = false; textDialog.notes = "**Sluice " + mixer.version + "**\n\nA virtual audio mixer for PipeWire: channels, what you hear and what your stream gets, voice settings, with OBS built in.\n\n" +
            "Free software under the GNU General Public License, version 3 or later. Third-party parts and their licences: docs/THIRD-PARTY.md.\n\n" +
            "[Project page](https://github.com/Matt-B-007/Sluice)"
        textDialog.open()
    }

    // the sound now: the engine's levels, or in the demo some movement
    property var levels: ({})
    property var levelDbs: ({})   // (0.16.0-beta.6: each channel's level in dB, for the bug report)
    property real phase: 0
    readonly property var demoSound: ({ game: 0.7, chat: 0.45, music: 0.55, browser: 0.3, mic: 0.6, system: 0.1, desktop: 0.35 })
    readonly property bool showingSound: win.visible && win.visibility !== Window.Minimized
    Timer {
        interval: Theme.frameMs; repeat: true; running: mixer.demo && mixer.snapshot === "" && win.showingSound
        onTriggered: { win.phase += 0.05; win.levels = win.demoLevels(win.phase) }
    }
    function demoLevels(t) {
        var out = {}
        for (var i = 0; i < channels.length; i++) {
            var c = channels[i], base = demoSound[c.id] || 0.3
            var v = Math.max(0, Math.min(1, base * (0.72 + 0.28 * Math.sin(t * 3 + i * 1.7) * Math.sin(t * 1.3 + i))))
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
        if (mixer.demo) { levels = demoLevels(0.6); keepDevices(demoDevices); obs = { status: "connected", version: "31.0", streaming: true } }
        var at = mixer.snapshot_view.split("@")[1]
        if (at) { var wh = at.split("x"); win.width = parseInt(wh[0]); win.height = parseInt(wh[1]) }
        if (mixer.snapshot === "" && (win.settings.hints_seen || []).indexOf("firstrun") < 0 && !mixer.demo) firstRun.open()
    }

    // OBS, once a second (the top bar's On air, Output's "connected")
    property var obs: ({})
    Timer {
        interval: 1000; repeat: true; running: !mixer.demo && win.visible
        triggeredOnStart: true
        onTriggered: win.obs = JSON.parse(mixer.obs_state() || "{}")
    }
    readonly property string airState: obs.status === "connected" ? (obs.streaming ? "streaming" : obs.recording ? "recording" : "") : ""

    Item {   // everything in the window (a snapshot is taken of this)
        id: shell
        anchors.fill: parent
        Rectangle { anchors.fill: parent; color: Theme.bg }
        TopBar {
            id: top
            x: win.margin; width: parent.width - 2 * win.margin
            tab: win.tab
            tabsX: win.layout === "full" ? win.leftCol + 16 : win.layout === "compact" ? 256 + 12 : 0
            small: win.layout === "strip"
            update: win.update
            airState: win.airState
            obsUp: win.obs.status === "connected"
            demo: mixer.demo
            onTabChosen: function(i) { win.tab = i; if (i !== 0) win.closeAdvanced() }
            onOpenOnAir: win.toggleOnAir()
            onUpdateClicked: win.tab = 1
            onDemoClicked: demoDialog.open()
        }
        Item {
            id: area
            x: win.margin; y: top.height + (win.layout === "strip" ? 8 : 24)
            width: parent.width - 2 * win.margin
            height: parent.height - y - statusBar.height - 8
            MixerPage {
                id: mixerPage
                anchors.fill: parent
                visible: win.tab === 0 && win.layout !== "strip"
                win: win
                compact: win.layout === "compact"
                selected: win.selected
                advancedOpen: advanced.visible
                hearState: win.hearState
                hearing: win.hearing
                obs: win.obs
                onChooseChannel: function(id) { win.selected = id }
                onMenuAsked: function(channel, from) {
                    cardMenu.channel = channel
                    var p = from.mapToItem(shell, from.width, from.height)
                    cardMenu.x = Math.max(8, Math.min(shell.width - cardMenu.width - 8, p.x - cardMenu.width))
                    cardMenu.y = Math.min(shell.height - 360, p.y + 4)
                    cardMenu.open()
                }
            }
            StripPage {
                anchors.fill: parent
                visible: win.tab === 0 && win.layout === "strip"
                win: win
            }
            SystemPage {
                anchors.fill: parent
                visible: win.tab === 1
                colWidth: win.layout === "full" ? win.leftCol : win.layout === "compact" ? 256 : 0
                gap: win.layout === "full" ? 16 : 12
                mixer: theMixer
                settings: win.settings
                update: win.update
                health: mixer.demo ? ({ state: "ok", title: "All good", delay: "11 ms", quality: "48 kHz", total: 0, bars: [], frames: 512 }) : (win.engineLive.health || ({ state: "ok", title: win.engineLive.status || "Starting", delay: "–", quality: "–", total: 0, bars: [] }))
                micChannel: win.micChannel
                mixes: win.mixes
                sinkList: win.sinkList
                sourceList: win.sourceList
                appsOnChannels: win.appsOnChannels
                appsAttention: win.appsAttention
                obs: win.obs
                lastCheck: win.lastCheckWords
                onAction: function(what) { win.act(what) }
            }
        }
        // the status line: how the sound is, and Solo while it is on
        Item {
            id: statusBar
            x: win.margin; width: parent.width - 2 * win.margin
            y: parent.height - height
            height: 40
            Rectangle { width: parent.width; height: 1; color: "#14d4eef6" }
            readonly property var h: mixer.demo ? ({ state: "ok" }) : (win.engineLive.health || ({ state: "ok" }))
            readonly property bool good: mixer.demo || (!!win.engineLive.running && (!h.state || h.state === "ok"))
            Rectangle {
                x: 0; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 1
                width: 8; height: 8; radius: 4
                color: win.solo !== "" ? Theme.yellow : statusBar.good ? Theme.you : statusBar.h.state === "bad" ? Theme.red : Theme.yellow
            }
            Text {
                x: 16; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 1
                width: parent.width - 16 - (key.visible ? key.width + 16 : 0)
                elide: Text.ElideRight
                textFormat: Text.StyledText
                text: win.solo !== "" ? "<font color='" + Theme.yellow + "'>Solo: you hear only " + win.soloName + " · click to stop</font>"
                    : (statusBar.good ? "All good" : (statusBar.h.title || win.engineLive.status || "Starting"))
                      + "<font color='" + Theme.dim + "'>"
                      + (mixer.demo ? " &nbsp;·&nbsp; 11 ms &nbsp;·&nbsp; 48 kHz" : (statusBar.h.delay ? " &nbsp;·&nbsp; " + statusBar.h.delay : "") + (statusBar.h.quality ? " &nbsp;·&nbsp; " + statusBar.h.quality : ""))
                      + (win.settings.duck_music && win.layout === "full" ? " &nbsp;·&nbsp; music lowers while you talk" : "") + "</font>"
                color: Theme.you
                font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                MouseArea { anchors.fill: parent; enabled: win.solo !== ""; cursorShape: Qt.PointingHandCursor; onClicked: win.setSolo("") }
            }
            Text {
                id: key
                visible: win.layout !== "strip" && win.tab === 0
                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; anchors.verticalCenterOffset: 1
                textFormat: Text.StyledText
                text: "outer ring <font color='" + Theme.you + "'>You</font> &nbsp;·&nbsp; inner ring <font color='" + Theme.stream + "'>Stream</font>"
                color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
            }
        }
        // Voice › Advanced, beside the mic card
        VoiceAdvanced {
            id: advanced
            visible: false
            z: 40
            property var forChannel: null
            x: win.layout === "strip" ? 8 : area.x + (win.layout === "full" ? win.leftCol : 256) + 8
            y: top.height + 8
            width: Math.min(580, shell.width - x - 8)
            height: shell.height - y - statusBar.height - 8
            channel: forChannel ? win.channelById(forChannel.id) : null
            forMic: !forChannel || !win.micChannel || forChannel.id === win.micChannel.id
            mixer: theMixer
            voice: { win.settingsTick; return forChannel ? JSON.parse(mixer.voice(forChannel.id) || "{}") : ({}) }
            settings: win.settings
            solo: win.solo
            onClosed: win.closeAdvanced()
            onSoloRequested: function(id) { win.setSolo(id) }
            onSavedPreset: win.settingsTick++
        }
        Rectangle {   // the little pointer from the drawer to the mic card (only when it is the mic's)
            visible: advanced.visible && win.layout !== "strip" && advanced.forMic
            z: 41
            x: advanced.x - 6; y: area.y + 300
            width: 12; height: 12; rotation: 45
            color: Theme.sheet
            Rectangle { width: 1; height: 12; color: Theme.edge }
            Rectangle { y: 11; width: 12; height: 1; color: Theme.edge }
        }
    }
    function toggleAdvanced(channel) { if (advanced.visible && advanced.forChannel && channel && advanced.forChannel.id === channel.id) closeAdvanced(); else { advanced.forChannel = channel; advanced.visible = !!channel } }
    function closeAdvanced() { advanced.visible = false; setSolo("") }
    // Solo: one effect heard alone (Advanced's S); said in the status line while it is on
    property string solo: ""
    readonly property string soloName: {
        var c = advanced.channel, e = c ? (c.effects || []).find(function(x) { return x.id === solo }) : null
        var names = { noise_gate: "the gate", noise_reducer: "noise removal", echo_reducer: "room echo", highpass: "the rumble cut", eq: "the tone curve", deesser: "Soften S sounds", compressor: "Even out", limiter: "the limit", gain: "the input level" }
        return e ? (names[e.type] || e.type) : ""
    }
    function setSolo(id) {
        var ch = advanced.forChannel
        solo = id
        if (ch) mixer.set_preview(ch.id, id ? "solo:" + id : "")
    }

    // Tune my mic (the three measurements), with Undo afterwards
    property var beforeTune: null
    property var beforeTuneBase: null   // (0.16.0-beta.4: where the voice started from, which Undo puts back too)
    property string beforeTuneRoom: ""   // (0.16.0-beta.3: Tune my mic can choose a room, so Undo chooses the old one again)
    function tuneMic() {
        if (!micChannel) return
        beforeTune = JSON.parse(JSON.stringify(micChannel.effects || []))
        beforeTuneRoom = (JSON.parse(mixer.voice(micChannel.id) || "{}")).room || ""
        beforeTuneBase = micChannel.voice_base ? JSON.parse(JSON.stringify(micChannel.voice_base)) : null
        mixer.edit("mark_seen", JSON.stringify(["noise-chosen"]))   // (0.16.0-beta.3) Tune my mic decides noise removal
        measure.tune(micChannel)
    }
    function afterTune() {
        if (!beforeTune || !micChannel) return
        var was = beforeTune; beforeTune = null
        var now = micChannel.effects || []
        var moved = now.filter(function(e) { var o = was.find(function(x) { return x.id === e.id }); return !o || JSON.stringify(o.params || {}) !== JSON.stringify(e.params || {}) || !!o.bypass !== !!e.bypass })
        if (!moved.length) return
        var words = { noise_gate: "gate", noise_reducer: "noise removal", echo_reducer: "room echo", gain: "input level" }
        notice.show("Tuned your mic: " + moved.map(function(e) { return words[e.type] || e.type }).join(", ") + ".", "Undo", "", was)
    }
    function undoTune(was) {
        var ch = micChannel
        if (!ch) return
        var room = (JSON.parse(mixer.voice(ch.id) || "{}")).room || ""
        if (beforeTuneRoom && room !== beforeTuneRoom) mixer.apply_preset(ch.id, "room", beforeTuneRoom)
        for (var i = 0; i < was.length; i++) edit("restore_effect", [ch.id, was[i]])
        // an effect Tune my mic added (the Gain) goes again
        ;(ch.effects || []).forEach(function(e) { if (!was.some(function(x) { return x.id === e.id })) edit("remove_effect", [ch.id, e.id]) })
        // and where the voice started from, last: choosing the room again above wrote it down anew
        edit("set_voice_base", [ch.id, beforeTuneBase])
    }
    // Hear myself: five seconds recorded, then played back
    property string hearState: "idle"
    function hearMyself() {
        if (!micChannel) return
        // (0.16.0-beta.2: a muted mic recorded five seconds of silence, with no word why)
        if (win.micMuted && hearState === "idle") { say("Your microphone is muted, so there is nothing to hear. Unmute it (Ctrl+M), then try again."); return }
        var why = mixer.hear_myself(micChannel.id)
        if (why) { say(why); return }
        hearState = "recording"; hearPoll.start()
    }
    Timer {
        id: hearPoll; interval: 250; repeat: true
        onTriggered: {
            var st = JSON.parse(mixer.hear_myself_state() || "{}")
            win.hearState = st.state || "idle"
            if (st.error) win.say("Play back 5 s could not finish: " + st.error)
            if (win.hearState === "idle") stop()
        }
    }

    Rectangle {   // a problem with the settings, said plainly
        visible: mixer.problem !== ""
        anchors.bottom: parent.bottom; width: parent.width; height: 30
        color: "#40ff4d3d"
        Text { anchors.centerIn: parent; text: mixer.problem; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
    }
    function lazy(l) { l.active = true; return l.item }
    function shown(l) { return l.item !== null && l.item.visible }

    // A strip over the mixer (0.15.0-beta.21; 0.16.0-beta.1 its new look): a voice app moved to Sluice: Mic (Undo), what
    // OBS records twice, a new app (which channel?), talking while muted, Tune my mic's Undo. Each is said once; it goes
    // after half a minute or with ✕.
    property real movesSeen: -1
    property var noticesSeen: []
    function noticeLive(l) {
        var total = l.moves_total || 0
        if (movesSeen >= 0 && total > movesSeen) {
            var fresh = (l.moves || []).slice(0, total - movesSeen).filter(function(m) { return m[1] === "mic" })
            if (fresh.length) notice.show(fresh[0][0] + " now uses Sluice: Mic, so it gets your voice settings and your mute.", "Undo", fresh[0][0], [])
        }
        movesSeen = total
        var newNotices = (l.notices || []).filter(function(n) { return noticesSeen.indexOf(n) < 0 })
        if (newNotices.length) notice.show(newNotices[0], "Set up your apps", "", [])
        noticesSeen = l.notices || []
        sameGame(l.same_game)
        var recent = rememberApps(l.apps || [])
        if (!newNotices.length) askAboutDesktop(recent)
    }
    function onAChannel(key, name) {
        var k = key.toLowerCase(), n = (name || "").toLowerCase()
        return win.channels.some(function(c) { return (c.apps || []).some(function(a) { a = a.toLowerCase(); return a === k || a === n }) })
    }
    // the best guess for a new app's channel, by its name
    function guessChannel(key, name) {
        var t = (key + " " + name).toLowerCase()
        var by = [["browser", ["firefox", "chrome", "chromium", "brave", "vivaldi", "edge", "opera", "librewolf", "zen"]],
                  ["music", ["spotify", "music", "rhythmbox", "lollypop", "tidal", "deezer", "strawberry", "audacious", "vlc", "mpv"]],
                  ["chat", ["discord", "vesktop", "webcord", "teamspeak", "mumble", "zoom", "teams", "slack", "signal", "telegram"]],
                  ["game", ["steam", "game", "wine", "proton", "lutris", "heroic", "minecraft"]]]
        for (var i = 0; i < by.length; i++) if (by[i][1].some(function(w) { return t.indexOf(w) >= 0 }) && channels.some(function(c) { return c.id === by[i][0] })) return by[i][0]
        return ""
    }
    function askAboutDesktop(apps) {
        if (notice.visible || mixer.snapshot !== "") return
        var seen = win.settings.hints_seen || []
        var now = Date.now()
        // (0.16.0-beta.3) the desktop's own services (KDE's kded6 plays its notification sounds) are not asked about: they
        // go to a channel called System, if there is one, once, and otherwise stay on Desktop. (0.16.0-beta.4: also one
        // asked about before, while it is still on Desktop: kded6 was asked about in 0.16.0-beta.1 and stayed there. One
        // you put on a channel stays where you put it. 0.16.0-beta.7: with no System channel nothing is done or written
        // down, so they go there if you make one later.)
        var sys = win.channels.find(function(c) { return c.id === "system" || (c.label || "").toLowerCase() === "system" })
        var service = sys && apps.find(function(a) {
            var k = (a[0] || "").toLowerCase()
            return k && win.desktopService(k) && seen.indexOf("desktop-service:" + k) < 0 && seen.indexOf("placed-app:" + k) < 0
                && !win.onAChannel(a[0], a[1])
        })
        if (service) {
            win.edit("assign_app", [service[0], sys.id])
            win.placed(service[0], sys.id, "a desktop service", "desktop-service:")
            return
        }
        // (0.16.0-beta.4) a Steam game (Proton's too) goes to the Game channel without asking, if there is one: games were
        // asked about one by one. A game asked about before keeps your answer, and one placed before is not placed again.
        var game = apps.find(function(a) {
            var k = (a[0] || "").toLowerCase()
            return win.steamGame(k) && seen.indexOf("desktop-app:" + k) < 0 && seen.indexOf("placed-app:" + k) < 0
                && !win.onAChannel(a[0], a[1])
        })
        var gameChannel = win.channels.find(function(c) { return c.id === "game" || (c.label || "").toLowerCase() === "game" })
        if (game && gameChannel) {
            win.edit("assign_app", [game[0], gameChannel.id])
            win.placed(game[0], gameChannel.id, "a Steam game", "")
            return
        }
        // (0.16.0-beta.7) a question waits until you can see it: with the window in the tray it was asked there, went after
        // 30 seconds and was put off for ten minutes
        if (!looking()) return
        var fresh = apps.find(function(a) {
            var k = (a[0] || "").toLowerCase()
            return k && !win.sluiceOrVoiceApp(k) && !win.desktopService(k) && !win.wineHelper(k) && seen.indexOf("desktop-app:" + k) < 0 && !win.onAChannel(a[0], a[1])
                && !(win.askLater[k] && now < win.askLater[k])
        })
        if (!fresh) return
        // (0.16.0-beta.2) marked as asked only once answered: it was marked when it showed, so one that went unanswered
        // (the question goes after 30 seconds) was never asked again
        newApp(fresh[0], fresh[1])
    }
    // (0.16.0-beta.5) an app Sluice put on a channel by itself, written down as that, not as asked about: the bug report
    // listed plasmashell under "asked about", though it never was
    property var appsPlaced: []   // (for the bug report: this session's)
    function placed(key, channel, why, alsoMark) {
        var k = (key || "").toLowerCase()
        var marks = ["placed-app:" + k]
        if (alsoMark) marks.push(alsoMark + k)
        mixer.edit("mark_seen", JSON.stringify(marks))
        appsPlaced = appsPlaced.concat([(key || "") + " → " + (channel || "left on Desktop") + " (" + why + ")"])
    }
    // (0.16.0-beta.5) apps that played on Desktop in the last five minutes, so one that played only for a moment, or while
    // another message showed, is still asked about: DaVinci Resolve played five times in four seconds and never was
    // (0.16.0-beta.7: the five minutes start when you can see the window)
    property var recentApps: ({})
    // (a function: as a property it still said true just after the window was hidden)
    function looking() { return win.visible && win.visibility !== Window.Minimized }
    function rememberApps(apps) {
        var now = Date.now(), kept = {}
        Object.keys(recentApps).forEach(function(k) {
            if (!looking()) recentApps[k].until = now + 5 * 60 * 1000
            if (recentApps[k].until > now) kept[k] = recentApps[k]
        })
        apps.forEach(function(a) { if (a[0]) kept[a[0]] = { app: a, until: now + 5 * 60 * 1000 } })
        recentApps = kept
        return Object.keys(kept).map(function(k) { return kept[k].app })
    }
    // (0.16.0-beta.5) a Steam game held twice on one channel, by its Steam id and by an older name its stream also gives
    // ("cs2" beside "steam:730"), keeps only the Steam id. Wine's and Proton's own names are never taken off: such a name
    // may be there for other games too.
    function sameGame(pairs) {
        var generic = /^(wine|proton|pressure-vessel|steam$|svchost|explorer|services|winedevice|rundll32|start\.exe)/
        ;(pairs || []).forEach(function(p) {
            var key = (p[0] || "").toLowerCase(), names = (p[1] || []).map(function(n) { return n.toLowerCase() })
            win.channels.forEach(function(c) {
                var apps = (c.apps || []).map(function(a) { return a.toLowerCase() })
                if (apps.indexOf(key) < 0) return
                apps.forEach(function(a) {
                    if (a === key || names.indexOf(a) < 0 || generic.test(a)) return
                    win.edit("assign_app", [a, ""])
                    win.appsPlaced = win.appsPlaced.concat([a + " → taken off " + c.id + " (the same game as " + key + ", kept)"])
                })
            })
        })
    }
    // (0.16.0-beta.2) Sluice itself, OBS and voice apps (they are set up on their own) by whole words: "obs" inside a name
    // matched Obsidian too, which was then never asked about and could not be added to a channel
    readonly property var voiceApps: ["obs", "discord", "zoom", "teams", "skype", "mumble", "teamspeak", "slack", "webcord", "vesktop"]
    function sluiceOrVoiceApp(key) {
        var k = (key || "").toLowerCase()
        if (k.indexOf("sluice") === 0) return true
        var words = k.split(/[^a-z0-9]+/)
        return words.some(function(w) { return voiceApps.indexOf(w) >= 0 }) || k === "obs-studio" || k === "com.obsproject.studio"
    }
    // a Steam game, by the name Sluice gives it ("steam:1091500") or Proton's ("steam_app_1091500")
    function steamGame(k) { return /^steam:\d+$/.test(k) || /^steam_app_\d+$/.test(k) }
    // (0.16.0-beta.7) Wine's own programs, which play for whichever Windows program started them: not asked about (a game's
    // first sound came from svchost.exe, and a channel chosen for that would take every game's)
    function wineHelper(k) {
        return /^(svchost|services|explorer|winedevice|rundll32|plugplay|rpcss|conhost|wineboot|start|tabtip|cmd)\.exe$/.test(k) || k === "wineserver"
    }
    // the desktop's own services, by the name they play under (whole name, or the start of it for the families)
    function desktopService(k) {
        var exact = ["kded6", "kded5", "plasmashell", "kwin_wayland", "kwin_x11", "ksmserver", "kaccess", "kdeconnectd",
                     "systemsettings", "gnome-shell", "gnome-session-binary", "xdg-desktop-portal", "polkit-kde-authentication-agent-1",
                     "dunst", "mako", "swaync", "notification-daemon", "pipewire", "wireplumber", "speech-dispatcher"]
        return exact.indexOf(k) >= 0 || k.indexOf("xdg-desktop-portal") === 0 || k.indexOf("gsd-") === 0 || k.indexOf("polkit") === 0 || k.indexOf("org.kde.") === 0 && k.indexOf("daemon") > 0
    }
    // apps whose question was put off (Ask later, or no answer in 30 seconds): key → when it may be asked again
    property var askLater: ({})
    property var appsAnswered: []      // (for the bug report: this session's answers)
    function putOff(key) {
        var later = Object.assign({}, askLater)
        later[(key || "").toLowerCase()] = Date.now() + 10 * 60 * 1000
        askLater = later
    }
    function answered(key, channel) {
        mixer.edit("mark_seen", JSON.stringify(["desktop-app:" + (key || "").toLowerCase()]))
        appsAnswered = appsAnswered.concat([(key || "") + " → " + (channel || "left on Desktop")])
    }
    function newApp(key, name) {
        var choices = channels.filter(function(c) { return (c.devices || []).length === 0 && c.id !== "desktop" }).map(function(c) { return [c.id, c.label] })
        notice.show((name || key).replace(/ — .*$/, "") + " started playing sound. Which channel?", "", key, choices, guessChannel(key, name))
    }
    // (0.16.0-beta.2) talking, for the tray: the mic after its voice settings, whatever its Stream ring does (it went by the
    // Stream mix, so with the mic off the stream it never went green), and held 0.6 s after the last sound, so it does
    // not flip with every syllable
    property bool talkingNow: false
    property real talkingUntil: 0
    function watchTalking(outDb) {
        var now = Date.now()
        if (outDb !== undefined && outDb > -40) talkingUntil = now + 600
        var t = now < talkingUntil
        if (t !== talkingNow) talkingNow = t
    }
    // (0.16.0-beta.7) the engine says exactly -90 for no sound at all (under -120 dB). A very quiet microphone gives a lower
    // number than that (-100), and counted as silent.
    function noSound(db) { return db === -90 }
    // (0.16.0-beta.4) a microphone that sends nothing at all (below -120 dB: a real one hisses at least a little) for 10
    // seconds while Sluice has it on: unplugged, muted on the device itself, or the wrong input. Said once, and again only
    // after sound came back.
    property real silentSince: 0
    property bool toldSilent: false
    property real silentToldAt: 0   // (for the bug report)
    function watchSilentMic(inDb) {
        if (win.micMuted || inDb === undefined || mixer.demo || mixer.snapshot !== "") { silentSince = 0; return }
        if (!noSound(inDb)) { silentSince = 0; toldSilent = false; return }
        if (!silentSince) { silentSince = Date.now(); return }
        if (toldSilent || Date.now() - silentSince < 10000) return
        toldSilent = true
        silentToldAt = Date.now()
        var words = "Your microphone sends no sound at all. Is it plugged in, or muted on the device? Mic › its name chooses another input."
        if (win.visible && win.visibility !== Window.Minimized) notice.show(words, "", "", [])
        else if (tray.up) tray.item.tell("Sluice", words)
    }
    // (0.16.0-beta.6) the first time Listen is turned on: why it sounds a little late
    function listenTurnedOn() {
        if ((win.settings.hints_seen || []).indexOf("listen-note") >= 0 || mixer.snapshot !== "") return
        mixer.edit("mark_seen", JSON.stringify(["listen-note"]))
        notice.show("You now hear yourself, a little late (the sound goes through Sluice first). Most people turn Listen on only to check how they sound.", "", "", [])
    }
    // talking while your microphone is muted: said once each time it is muted, after 1.5 s of voice
    property real talkingSince: 0
    property bool toldMuted: false
    function watchMutedTalk(inDb) {
        if (!win.micMuted || inDb === undefined || win.settings.warn_talking_muted === false) { talkingSince = 0; toldMuted = false; return }
        if (inDb > -30) {
            if (!talkingSince) talkingSince = Date.now()
            else if (!toldMuted && Date.now() - talkingSince > 1500) {
                toldMuted = true
                var words = "You're talking, but your microphone is muted."
                if (win.visible && win.visibility !== Window.Minimized) notice.show(words, "Unmute", "", [])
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
        property var choices: []        // a new app: [[channel id, label], …]
        property string guess: ""
        property var undo: []           // Tune my mic: the effects as they were
        property alias text: noticeText.text
        function show(words, act, who, extra, guessed) {
            text = words; action = act; app = who || ""
            choices = act === "" && who ? (extra || []) : []
            undo = act === "Undo" && !who ? (extra || []) : []
            guess = guessed || ""
            visible = true; noticeTimer.restart()
        }
        visible: false
        x: win.layout === "strip" ? 8 : area.x + (win.layout === "full" ? win.leftCol : 256) + 16
        width: (win.layout === "strip" ? shell.width - 16 : area.width - (win.layout === "full" ? win.leftCol : 256) - 32)
        y: shell.height - statusBar.height - height - 16
        height: choicesRow.visible ? 84 : Math.max(48, noticeText.implicitHeight + 24)
        color: Theme.sheet
        border.color: "#88d4eef6"
        radius: 2
        Rectangle { width: 3; height: parent.height; color: Theme.you }
        Accessible.role: Accessible.AlertMessage
        Accessible.name: text
        Text {
            id: noticeText
            x: 18; y: notice.choices.length ? 14 : (notice.height - height) / 2
            width: notice.width - x - (noticeButton.visible ? noticeButton.width + 12 : 0) - 48
            wrapMode: Text.WordWrap
            color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
        }
        Flow {
            id: choicesRow
            visible: notice.choices.length > 0
            x: 18; y: 44; width: notice.width - 140
            spacing: 6
            Repeater {
                model: notice.choices
                HudButton {
                    required property var modelData
                    height: 26; text: modelData[1]
                    checked: modelData[0] === notice.guess
                    onClicked: { win.edit("assign_app", [notice.app, modelData[0]]); win.answered(notice.app, modelData[0]); notice.visible = false }
                }
            }
        }
        HudButton {
            id: noticeButton
            visible: notice.action !== "" || notice.choices.length > 0
            anchors.right: noticeClose.left; anchors.rightMargin: 8
            y: notice.choices.length ? 44 : (notice.height - height) / 2
            height: 26
            text: notice.choices.length ? "Ask later" : notice.action
            onClicked: {
                if (notice.choices.length) { win.putOff(notice.app); notice.visible = false; return }
                if (notice.action === "Undo" && notice.app) {
                    var skip = (win.settings.mic_auto_skip || []).slice()
                    var key = notice.app.toLowerCase()
                    if (skip.indexOf(key) < 0) skip.push(key)
                    mixer.choose_setting("mic_auto_skip", JSON.stringify(skip))
                } else if (notice.action === "Undo") win.undoTune(notice.undo)
                else if (notice.action === "Unmute") win.setMicMuted(false)
                else win.act("apps")
                notice.visible = false
            }
        }
        Text {
            id: noticeClose
            anchors.right: parent.right; anchors.rightMargin: 16; y: 12
            text: "✕"; color: closeMouse.containsMouse ? Theme.you : Theme.dim
            font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
            // (✕ on a new app's question: it stays on Desktop, and is not asked again)
            MouseArea { id: closeMouse; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { if (notice.choices.length) win.answered(notice.app, ""); notice.visible = false } }
            Accessible.role: Accessible.Button; Accessible.name: "Close the notice"
        }
        Text {
            visible: notice.choices.length > 0
            anchors.right: noticeClose.left; anchors.rightMargin: 12; y: 13
            text: "plays on Desktop until you pick"; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(10.5)
        }
        // (a new app's question not answered in time is asked again in ten minutes: 0.16.0-beta.2)
        Timer { id: noticeTimer; interval: 30000; onTriggered: { if (notice.choices.length) win.putOff(notice.app); notice.visible = false } }
    }
    // what System › Help and the health column ask for
    property string lastCheckWords: ""
    property real lastCheckAt: 0
    Timer { interval: 30000; repeat: true; running: win.lastCheckAt > 0; onTriggered: win.lastCheckWords = win.agoWords(win.lastCheckAt) }
    function agoWords(t) { var m = Math.round((Date.now() - t) / 60000); return m < 1 ? "just now" : m === 1 ? "a minute ago" : m + " minutes ago" }
    function act(what) {
        if (what === "apps") lazy(appSetupLoader).start()
        else if (what === "firstrun") firstRun.open()
        else if (what === "whatsnew") { var w = lazy(whatsNewLoader); w.notes = mixer.whats_new(); w.open() }
        else if (what === "shortcuts") win.showShortcuts()
        else if (what === "check") {
            textDialog.title = "Setup check"; textDialog.plain = false; textDialog.notes = win.setupText(mixer.cli(JSON.stringify(["--diagnose"]))); textDialog.open()
            lastCheckAt = Date.now(); lastCheckWords = "just now"
        }
        else if (what === "glitch") win.say(mixer.mark_glitch())
        else if (what === "report") { var r = lazy(reportLoader); r.extra = win.reportExtra(); r.start() }
        else if (what === "hear") win.toggleHear()
        else if (what === "onair") lazy(onAirLoader).open()
        else if (what === "about") win.showAbout()
        else if (what === "project") Qt.openUrlExternally("https://github.com/Matt-B-007/Sluice")
        else if (what === "discord") Qt.openUrlExternally("https://discord.gg/awDvJ5Vj2S")
        else if (what === "uninstall") { win.raiseWindow(); lazy(uninstallLoader).start() }
    }
    // (0.16.0-beta.1) what only the window knows, for the bug report: its size and layout, the tab, the voice dials,
    // Solo, first run and the last setup check
    // What only the window knows, for the bug report's "The window" section (before the log). (0.16.0-beta.2: the voice,
    // first run and the warning are in Settings already and are not said twice; Solo, Advanced, new apps, the tray and
    // whether the mixer fits are added)
    function reportExtra() {
        var lines = ["window " + win.width + "×" + win.height + ", layout " + win.layout + " (full, compact or strip), tab " + ["Mixer", "System"][win.tab]]
        if (win.layout !== "strip")
            lines.push("mixer: " + mixerPage.cardsShown + " of " + mixerPage.cardCount + " channel cards show without scrolling; the mic card drawn at "
                       + Math.round(mixerPage.micSize * 100) + "% (smaller when the window is short)"
                       // (0.16.0-beta.5) whether the cards were shrunk to fit, and the mic card narrowed with them
                       + (mixerPage.fitK < 1 ? "; the cards drawn at " + Math.round(mixerPage.fitK * 100) + "% to fit"
                          + (mixerPage.squeezed ? ", the mic card narrowed to " + mixerPage.micW + " px" : "") : ""))
        var ac = advanced.forChannel
        lines.push("Voice › Advanced: " + (advanced.visible && ac ? "open, for " + ac.label : "closed")
                   + "; Solo: " + (win.solo ? win.soloName : "off"))
        lines.push("setup check " + (lastCheckAt ? "run " + agoWords(lastCheckAt) : "not run in this session"))
        var later = Object.keys(win.askLater).filter(function(k) { return Date.now() < win.askLater[k] })
        lines.push("new apps: " + (notice.visible && notice.choices.length ? "asking about " + notice.app + " now" : "nothing being asked")
                   + "; put off this session: " + (later.length ? later.join(", ") : "none")
                   + "; answered this session: " + (win.appsAnswered.length ? win.appsAnswered.join(", ") : "none")
                   + "; placed by themselves this session: " + (win.appsPlaced.length ? win.appsPlaced.join(", ") : "none"))
        // (0.16.0-beta.6) each channel's level as the report was made, as the rings show it: a ring that does not go clear
        // says which channel and how loud
        lines.push("levels now (You / Stream, after each channel's level): " + (win.channels.length ? win.channels.map(function(c) {
            var d = win.levelDbs[c.id] || {}
            var word = function(v) { return v === undefined ? "?" : v <= -89 ? "silent" : v + " dB" + (v <= Theme.meterFloorDb ? " (ring clear)" : "") }
            return c.id + " " + word(d.monitor) + " / " + word(d.stream)
        }).join("; ") : "no channels"))
        // (0.16.0-beta.7) what comes in from the microphone, before its effects: "mic silent" above can be the gate at work
        var into = win.levels.__in
        lines.push("microphone input now, before its effects: " + (into === undefined ? "?" : noSound(into) ? "no sound at all" : Math.round(into) + " dB"))
        // (0.16.0-beta.5) the warning about a microphone that sends nothing at all
        lines.push("silent microphone warning: " + (silentToldAt ? "said " + agoWords(silentToldAt) : "not said this session")
                   + (silentSince ? "; silent now for " + Math.round((Date.now() - silentSince) / 1000) + " s" : ""))
        lines.push("tray: " + (tray.up ? tray.item.state + (tray.item.dot ? " with a " + tray.item.dot + " dot" : "") + ", the logo's colours (0.16.0-beta.5: the same on a light or a dark panel)" : "not shown (no tray on this desktop, or not started yet)"))
        lines.push("hear my stream " + (win.hearing ? "on" : "off"))
        return lines.join("\n")
    }
    // The setup check (sluice --diagnose), to read in the window: a mark and the line for each check, what needs doing first
    function setupText(raw) {
        var bad = [], good = [], other = []
        raw.split("\n").forEach(function(l) {
            var m = /^(OK|FAIL|MISS|--)\s+(.*)$/.exec(l)
            if (!m) return
            var parts = m[2].split(/: (.*)/), name = parts[0], said = parts[1] || ""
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
    function sourceName(name) {
        for (var i = 0; i < sourceList.length; i++) if (sourceList[i][0] === name) return sourceList[i][1]
        return name
    }
    function toggleOnAir() { if (shown(onAirLoader)) onAirLoader.item.close(); else lazy(onAirLoader).open() }
    property alias dialogs: dialogsItem
    property alias advancedPanel: advanced
    property alias addSheet: addSheetItem
    ChannelDialogs { id: dialogsItem; parent: shell; anchors.fill: parent; mixer: theMixer; live: win.engineLive; sources: win.sourceList; apps: win.appList; channels: win.channels }
    AddChannelSheet { id: addSheetItem; parent: shell; mixer: theMixer; channels: win.channels; appList: win.appList; sourceList: win.sourceList }
    ChannelMenu {
        id: cardMenu
        parent: shell
        mixer: theMixer
        settings: win.settings
        appNames: win.appNames
        channel: null
        onRenameAsked: function(c) { dialogs.openRename(c) }
        onAppsAsked: function(c) { dialogs.openApps(c) }
        onInputsAsked: function(c) { dialogs.openInputs(c) }
        onRemoveAsked: function(c) { dialogs.openRemove(c) }
        onEffectsAsked: function(c) { win.toggleAdvanced(c) }
    }
    MeasureDialog {
        id: measure
        parent: shell
        mixer: theMixer
        effects: win.micChannel ? (win.micChannel.effects || []) : []
        onClosed: win.afterTune()
    }
    Loader { id: onAirLoader; active: false; sourceComponent: Component { OnAirPanel { parent: shell; mixer: theMixer; settings: win.settings; live: win.engineLive; onHearChanged: function(on) { mixer.set_hear_broadcast(on); win.hearing = on } } } }
    FirstRun {
        id: firstRun
        parent: shell
        mixer: theMixer
        micChannel: win.micChannel
        channels: win.channels
        mixes: win.mixes
        appNames: win.appNames
        sourceList: win.sourceList
        sinkList: win.sinkList
        levels: win.levels
        obs: win.obs
        appsAttention: win.appsAttention
        hearState: win.hearState
        onTuneRequested: win.tuneMic()
        onAppsRequested: win.act("apps")
        onHearRequested: win.hearMyself()
        onFinished: { win.lastCheckAt = Date.now(); win.lastCheckWords = "just now" }
    }
    Loader { id: whatsNewLoader; active: false; sourceComponent: Component { WhatsNew { parent: shell; mixer: theMixer } } }
    TextDialog { id: textDialog; parent: shell }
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
            HudButton { visible: mixer.problem !== ""; text: "Reset"; checked: true; onClicked: { textDialog.title = "Reset"; textDialog.plain = true; textDialog.notes = mixer.reset_settings(); demoDialog.close(); textDialog.open() } }
        ]
    }
    Loader { id: uninstallLoader; active: false; sourceComponent: Component { UninstallDialog { parent: shell; mixer: theMixer } } }
    Loader { id: appSetupLoader; active: false; sourceComponent: Component { AppSetupDialog { parent: shell; mixer: theMixer; channels: win.channels; settings: win.settings } } }
    Loader { id: reportLoader; active: false; sourceComponent: Component { ReportDialog { parent: shell; mixer: theMixer } } }

    // updates: checked once a day at start (System › Updates), shown in the top bar
    property var update: ({})
    function readUpdate() { var t = mixer.update_state(); if (t) win.update = JSON.parse(t) }
    Timer {
        interval: 15000; running: !mixer.demo && mixer.snapshot === "" && !!win.settings.check_daily
        onTriggered: mixer.check_daily(!!win.settings.auto_update)
    }

    // the tray (optional: see Tray.qml), and what closing the window does (System › App › When I close the window)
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
                return win.talkingNow ? "talking" : "idle"
            })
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
    Timer {
        interval: 1500; running: mixer.minimized; repeat: false
        onTriggered: if (!(tray.up && (win.settings.close_action || "tray") !== "quit")) win.showMinimized()
    }
    onClosing: function(close) {
        if (!quitting && (win.settings.close_action || "tray") !== "quit" && tray.up) {
            close.accepted = false
            win.hide()
        } else {
            Qt.quit()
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
    Connections {
        target: mixer
        function onControl_asked(asked) {
            if (asked.indexOf("show") >= 0) { win.show(); win.raise(); win.requestActivate() }
            if (asked.indexOf("on-air") >= 0) win.toggleOnAir()
        }
        function onQuit_asked() { Qt.quit() }
        function onUpdate_changed() { win.readUpdate() }
    }

    // the engine's levels, as often as the meters redraw while something shows them; four times a second in the tray
    property var engineLive: ({})
    Timer {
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
                var lv = {}, dbs = {}
                var ids = ["monitor", "stream"]
                for (var j = 0; j < ids.length; j++) {
                    var m = ids[j]
                    var muted = c.mutes && c.mutes[m]
                    var db = muted ? -90 : pair[0] + (c.levels && c.levels[m] !== undefined ? c.levels[m] : 0)
                    lv[m] = Theme.meterPos(db)   // (0.16.0-beta.6: the rings' own scale; faint noise is silence)
                    dbs[m] = muted ? -90 : Math.round(db * 10) / 10
                }
                out[c.id] = lv
                levelDbs[c.id] = dbs
            }
            if (win.micChannel && l.channels[win.micChannel.id]) {
                out.__in = l.channels[win.micChannel.id][1]
                out.__out = l.channels[win.micChannel.id][0]
            }
            win.watchMutedTalk(out.__in)
            win.watchSilentMic(out.__in)
            win.watchTalking(out.__out)
            out.__mixes = l.mixes || {}
            win.levels = out
        }
    }

    // SLUICE_SNAPSHOT: draw once into a picture and quit (the screenshots and the tests). SLUICE_SNAPSHOT_VIEW picks a part.
    // (0.16.0-beta.2: a function, so the test robot can open the view again after each button it presses)
    Timer {
        interval: 100; running: mixer.snapshot !== "" && win.snapView !== ""; repeat: false
        onTriggered: win.applySnapView()
    }
    // (0.16.0-beta.2) what must not overlap, said where tools/test-window.sh sees it ("Error:"), just before the picture
    Timer {
        id: layoutCheck; interval: 900; running: mixer.snapshot !== ""
        onTriggered: {
            if (mixerPage.visible && mixerPage.micOverlaps) console.warn("Sluice layout Error: the mic card's buttons overlap its Noise, Tone and Steady (" + win.width + "×" + win.height + ")")
            if (firstRun.visible && !firstRun.fits) console.warn("Sluice layout Error: first run's steps do not fit (" + win.width + "×" + win.height + ")")
        }
    }
    function applySnapView() {
        if (win.snapView === "") return
        {
            var v = win.snapView, mic = win.micChannel
            if (v === "system") win.tab = 1
            else if (v === "system-search") { win.tab = 1 }
            else if (v === "advanced" && mic) win.toggleAdvanced(mic)
            else if (v === "solo" && mic) { win.toggleAdvanced(mic); var e = (mic.effects || []).find(function(x) { return x.type === "deesser" }) || (mic.effects || [])[0]; if (e) win.solo = e.id }
            else if (v === "selected") win.selected = (win.channels.find(function(c) { return c.id === "game" }) || win.channels[1]).id
            else if (v === "onair") lazy(onAirLoader).open()
            else if (v === "notice") notice.show("Discord now uses Sluice: Mic, so it gets your voice settings and your mute.", "Undo", "Discord", [])
            else if (v === "newapp") win.newApp("firefox", "Firefox")
            else if (v === "tuned") notice.show("Tuned your mic: gate, input level.", "Undo", "", [])
            else if (v === "inputs" && mic) dialogs.openInputs(mic)
            else if (v === "apps") dialogs.openApps(win.channels.find(function(c) { return c.id === "music" }) || win.channels[1])
            else if (v === "rename") dialogs.openRename(win.channels.find(function(c) { return c.id === "music" }) || win.channels[1])
            else if (v === "add") addSheetItem.open()
            else if (v === "menu") { cardMenu.channel = win.channels.find(function(c) { return c.id === "music" }) || win.channels[1]; cardMenu.x = shell.width / 2; cardMenu.y = 100; cardMenu.open() }
            else if (v === "firstrun") firstRun.open()
            else if (v === "firstrun2") { firstRun.open(); firstRun.step = 1 }
            else if (v === "firstrun3") { firstRun.open(); firstRun.step = 2 }
            else if (v === "firstrun4") { firstRun.open(); firstRun.step = 3 }
            else if (v === "uninstall") lazy(uninstallLoader).start()
            else if (v === "appsetup") lazy(appSetupLoader).start()
            else if (v === "measure" && mic) measure.begin("room", mic)
            else if (v === "shortcuts") win.showShortcuts()
            else if (v === "whatsnew") { var wn = lazy(whatsNewLoader); wn.notes = mixer.whats_new(); wn.open() }
            else if (v === "report") { var r = lazy(reportLoader); r.extra = win.reportExtra(); r.start() }
            else if (v === "muted") win.demoMuted = true
            else if (v === "setup") { textDialog.title = "Setup check"; textDialog.plain = false; textDialog.notes = win.setupText("OK   PipeWire: running\nFAIL WirePlumber: not running or not installed (it connects apps to devices). To install: sudo pacman -S --needed wireplumber; then: systemctl --user enable --now wireplumber\n--   Sound card inputs: none"); textDialog.open() }
        }
    }
    Timer {
        interval: 1400; running: mixer.snapshot !== ""; repeat: false
        // (the window's root item: the menus and lists open above the window's content, in its overlay. A newer Qt (6.8 on)
        // will not grab an item QML did not make, "it has no QML engine": then the shell, without the menus (0.16.0-beta.1))
        onTriggered: {
            const save = function(result) { result.saveToFile(mixer.snapshot); Qt.quit() }
            const root = win.contentItem.parent
            if (!root || !root.grabToImage(save)) shell.grabToImage(save)
        }
    }
}
