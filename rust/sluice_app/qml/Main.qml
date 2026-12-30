// SPDX-License-Identifier: GPL-3.0-or-later
// Sluice's window (0.16.0-beta.10: the new look). The top: the search (Ctrl+K), Mixer and Settings, On air. The mixer: a strip for
// each channel, and beside it the panel of the one that is chosen. A line at the bottom: how the sound is, and the keys.
// The window adapts: from 1000 pixels wide the panel stands beside the mixer; from 700 it opens over it; below that the
// channels are rows.
import QtQuick
import QtQuick.Controls
import QtQuick.Window
import Sluice

ApplicationWindow {
    id: win
    palette.window: Theme.bg
    palette.windowText: Theme.text
    palette.base: Theme.well
    palette.alternateBase: Theme.sheet
    palette.text: Theme.text
    palette.button: Theme.chosen
    palette.buttonText: Theme.text
    palette.highlight: Theme.stream
    palette.highlightedText: Theme.ink
    palette.mid: "#55ffffff"
    palette.dark: "#33ffffff"
    palette.light: Theme.chosen
    palette.placeholderText: Theme.dim
    width: 1280; height: 720
    readonly property string snapView: mixer.snapshot_view.split("@")[0]
    minimumWidth: 300; minimumHeight: 440
    visible: !mixer.minimized
    title: "Sluice"
    color: Theme.bg

    Mixer { id: theMixer }
    property alias mixer: theMixer
    readonly property var self: win         // (for the parts made when they are needed, whose own `win` hides the id)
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
    property var appAliases: ({})      // (0.16.0-beta.10: a game's other names, as its program's, to the key a channel holds)
    function loadAppNames() {
        var names = {}, others = {}
        var list = mixer.demo ? [{ key: "steam:1086940", name: "Baldur's Gate 3" }] : JSON.parse(mixer.installed_apps(false) || "[]")
        for (var i = 0; i < list.length; i++) {
            names[list[i].key] = list[i].name
            ;(list[i].aliases || []).forEach(function(a) { if (!others[a]) others[a] = list[i].key })
        }
        appNames = names
        appAliases = others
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
    // (as the engine has it: a channel that only carries what an output plays is not a microphone, 0.16.0-beta.12)
    function hasMic(c) { return (c.devices || []).some(function(d) { return d.slice(-8) !== ".monitor" }) }
    readonly property var micChannel: channels.find(hasMic) || null
    Binding { target: Theme; property: "dataDir"; value: mixer.data_dir }
    Binding { target: Theme; property: "textSize"; value: win.settings.text_size || "normal" }
    Binding { target: Theme; property: "reduce"; value: !!win.settings.reduce_effects }
    readonly property bool micMuted: mixer.demo ? demoMuted : !!win.engineLive.mic_muted
    property bool demoMuted: false
    function edit(op, args) { return mixer.edit(op, JSON.stringify(args)) }

    // the layout, and what is shown
    readonly property string layout: width >= 1000 ? "full" : width >= 700 ? "compact" : "rows"
    property int tab: 0                      // 0 the mixer, 1 Settings
    property string selected: ""             // the chosen channel's id, or "output"
    property bool panelOpen: false           // (its panel, where it opens over the mixer)
    property string tuning: ""               // the channel whose voice or effects are being fine-tuned, in the mixer's place
    onLayoutChanged: panelOpen = false
    onTabChanged: { panelOpen = false; if (tab !== 0) closeTuning() }
    function choose(id) { if (id !== "" && selected !== id) selected = id }
    onChannelIdsChanged: if (channelIds.length > 0 && selected !== "" && selected !== "output" && channelIds.indexOf(selected) < 0) selected = micChannel ? micChannel.id : (channelIds[0] || "output")

    // ------------------------------------------------------------------------------------------- the channels, as shown
    // While a level is held (a drag, the wheel) every place that shows it moves with it; it is saved when it is let go.
    property string heldChannel: ""
    property var heldLevels: ({ monitor: NaN, stream: NaN })
    function levelSaved(id, which) {
        if (id === "output") return mixById(which).gain_db || 0
        var l = channelById(id).levels
        return l && l[which] !== undefined ? l[which] : 0
    }
    function levelShown(id, which) { settings; return heldChannel === id && !isNaN(heldLevels[which]) ? heldLevels[which] : levelSaved(id, which) }
    function clampDb(db) { return Math.max(Theme.minDb, Math.min(Theme.maxDb, db)) }
    function setLevel(id, which, db) { if (id === "output") edit("set_master", [which, clampDb(db)]); else mixer.set_level(id, which, clampDb(db)) }
    function moveLevel(id, which, db) {
        db = clampDb(db)
        if (heldChannel !== id) { letGo(); heldChannel = id; mixer.hold(true) }
        var now = { monitor: heldLevels.monitor, stream: heldLevels.stream }, other = which === "monitor" ? "stream" : "monitor"
        now[which] = db
        // (moved together: the other one by as much)
        if (id !== "output" && channelById(id).linked) now[other] = clampDb(levelSaved(id, other) + db - levelSaved(id, which))
        heldLevels = now
        setLevel(id, which, db)
    }
    function letGo() {
        if (heldChannel === "") return
        mixer.hold(false)
        heldChannel = ""; heldLevels = { monitor: NaN, stream: NaN }
    }
    function isMuted(id, which) {
        if (id === "output") return !!mixById(which).mute
        var c = channelById(id)
        // (0.16.0-beta.12: Mute me everywhere silences a second microphone too, and its strip did not say so)
        return (micMuted && hasMic(c)) || !!(c.mutes && c.mutes[which])
    }
    function setMuted(id, which, on) {
        if (id === "output") { mixer.set_mix_mute(which, on); return }
        var mine = micChannel !== null && id === micChannel.id
        if (micMuted && hasMic(channelById(id))) return      // (muted everywhere: each on its own says nothing then)
        mixer.set_mute(id, which, on)
        if (mine && which === "monitor" && !on) listenTurnedOn()
    }
    function flipMute(which) { if (selected !== "") setMuted(selected, which, !isMuted(selected, which)) }
    function flipLink() { if (selected !== "" && selected !== "output") mixer.set_linked(selected, !channelById(selected).linked) }
    function liveOf(id, which) { if (id === "output") return mixLive(which); var l = levels[id]; return l ? l[which] || 0 : 0 }
    // the sound of a channel right now, in dB (a word every fifth of a second, not a meter)
    function nowDb(id, which) {
        if (mixer.demo) { var p = liveOf(id, which); return p <= 0 ? -90 : Theme.posToDb(p) }
        var d = levelDbs[id]
        return d && d[which] !== undefined ? d[which] : -90
    }
    // (0.16.0-beta.17: every channel's at once, five times a second, so that they can be read)
    property var nowDbs: ({})
    Timer {
        interval: 200; repeat: true; triggeredOnStart: true; running: win.showingSound
        onTriggered: {
            var out = {}, mixes = levels.__mixes || {}
            channelIds.forEach(function(id) { out[id] = { monitor: nowDb(id, "monitor"), stream: nowDb(id, "stream") } })
            out.output = mixer.demo ? { monitor: nowDb("output", "monitor"), stream: nowDb("output", "stream") } : { monitor: mixes.monitor, stream: mixes.stream }
            nowDbs = out
            var t = Date.now()
            channelIds.forEach(function(id) { if (out[id].stream > -60) playedAt[id] = t })
            lookAtViewers()
        }
    }
    function nowWords(id, which, muted) {
        var d = (nowDbs[id] || {})[which]
        return muted || d === undefined || d <= -60 ? "–" : Math.round(d).toString().replace("-", "−") + " dB"
    }
    function countWords(n, word) { return n === 0 ? "None" : n + " " + word + (n === 1 ? "" : "s") }
    // where You plays: its name, and whether it is there (0.16.0-beta.18)
    readonly property var headphones: {
        win.settings
        var now = (mixById("monitor") || {}).device || ""
        if (now === "") return { name: "Your default output", there: true }
        for (var i = 0; i < sinkList.length; i++) if (sinkList[i][0] === now) return { name: sinkList[i][1], there: true }
        return { name: now, there: false }
    }
    readonly property string micName: !micChannel ? "No microphone" : (micChannel.devices || [])[0] ? sourceName(micChannel.devices[0]) : "Your default microphone"
    // (without the sound card's words after it: "Elgato Wave XLR Pro", not "… Multichannel Input")
    readonly property string micShort: micName.replace(/ (Multichannel|Analog|Stereo|Mono|Digital)\b.*$/, "")
    function iconOf(c) {
        var t = (c.id + " " + (c.label || "")).toLowerCase()
        if ((c.devices || []).length) return "mic"
        if (c.id === "desktop") return "monitor"
        var by = [["globe", /browser|web|internet/], ["gamepad-2", /game|play/], ["message-circle", /chat|voice|discord|call|friend|guest/], ["music", /music|song|radio|spotify/],
                  ["bell", /system|alert|notif|sound/], ["video", /obs|video|film|movie|stream/]]
        for (var i = 0; i < by.length; i++) if (by[i][1].test(t)) return by[i][0]
        return "layers"
    }
    // a channel's apps as people read them: [{key, name, playing}, …], what plays now first
    function playingKey(a) { var k = (a[0] || "").toLowerCase(); return appAliases[k] || k }
    function appsOf(c) {
        var now = appList.map(playingKey), out = [], unknown = 0
        ;(c.apps || []).forEach(function(k) {
            var live = appList.find(function(a) { return playingKey(a) === k.toLowerCase() || (a[0] || "").toLowerCase() === k.toLowerCase() })
            var name = appNames[k] || (k.indexOf("steam:") === 0 ? "" : live && live[1] ? live[1].replace(/ — .*$/, "") : k)
            // (0.16.0-beta.2) Steam games this computer's Steam does not know are counted once, not "A Steam game" each
            if (!name) { unknown++; return }
            out.push({ key: k, name: name.charAt(0).toUpperCase() + name.slice(1), playing: !!live })
        })
        if (c.id === "desktop") appList.forEach(function(a) { if (a[0] && !onAChannel(a[0], a[1])) out.push({ key: a[0], name: (a[1] || a[0]).replace(/ — .*$/, ""), playing: true }) })
        out.sort(function(a, b) { return (b.playing ? 1 : 0) - (a.playing ? 1 : 0) })
        if (unknown) out.push({ key: "", name: unknown === 1 ? "A Steam game not installed" : unknown + " Steam games not installed", playing: false })
        return out
    }
    // "VLC media player", without "(LibVLC 3.0.24)" (0.16.0-beta.17)
    function shortName(n) { return n.replace(/ \((Lib|Vulkan|OpenGL|DirectX|ALSA)[^)]*\)$/, "") }
    // what a strip, a row and the side panel say about a channel
    function stripInfo(id) {
        if (id === "output") return { icon: "audio-lines", label: "Output", sub: "All of it", long: "Everything, mixed", alert: false, apps: false, fixed: true, linked: false, locked: false,
                                      youMuted: isMuted("output", "monitor"), streamMuted: isMuted("output", "stream") }
        var c = channelById(id), mine = micChannel !== null && id === micChannel.id
        var info = { icon: iconOf(c), label: c.label || "", alert: false, apps: false, fixed: false, linked: !!c.linked, locked: hasMic(c) && micMuted, youMuted: isMuted(id, "monitor"), streamMuted: isMuted(id, "stream") }
        if (mine) {
            info.icon = micMuted ? "mic-off" : "mic"
            info.alert = micMuted || !!(c.mutes && c.mutes.chat)
            info.sub = micMuted ? "Muted" : info.alert ? "Voice chat muted" : micShort.replace(/^(Elgato|Your) (?=.{6})/, "")
            info.long = micShort
            return info
        }
        // (0.16.0-beta.13) Mic with nothing plugged in or chosen: it looked like any channel, "No apps yet"
        if (id === "mic" && micChannel === null && !(c.apps || []).length) {
            info.icon = "mic-off"; info.sub = "No microphone"; info.long = "No microphone chosen"; info.alert = true; info.empty = true
            return info
        }
        var apps = appsOf(c), inputs = (c.devices || []).map(function(d) { return d === "" ? "Default mic" : sourceName(d) })
        var names = inputs.concat(apps.map(function(a) { return shortName(a.name) })), playing = apps.filter(function(a) { return a.playing }).length
        info.apps = id !== "desktop"
        // (0.16.0-beta.17: by its name each, and without the version, for a wide strip; and what the mark by the name says)
        if (names.length && !(hasMic(c) && micMuted)) info.names = names
        info.fx = (c.effects || []).filter(function(e) { return !e.bypass && e.type !== "limiter" }).map(function(e) { return effectWords[e.type] || e.type }).join(", ")
        info.sub = names.length ? names[0] + (names.length > 1 ? " +" + (names.length - 1) : "") : id === "desktop" ? "Other apps" : "No apps yet"
        if (info.locked) { info.alert = true; info.sub = "Muted with your mic" }
        info.long = id === "desktop" ? "Every other app" : names.length === 0 ? "No apps yet" : (inputs.length ? countWords(inputs.length, "input") + (apps.length ? ", " : "") : "") + (apps.length ? countWords((c.apps || []).length, "app") + (playing ? ", " + playing + " playing" : "") : "")
        return info
    }

    // ------------------------------------------------------------------------------------------------- how the sound is
    readonly property var health: mixer.demo ? ({ state: "ok", title: "All good", delay: "11 ms", quality: "48 kHz", total: 0, bars: [], frames: 512 }) : (engineLive.health || ({ state: "ok", bars: [] }))
    property bool demoStopped: false        // (the drawing test's: the sound system away)
    readonly property bool soundRuns: (mixer.demo && !demoStopped) || !!engineLive.running
    // (0.16.0-beta.13) said across the top once it has lasted a moment: it was one small line at the bottom, over a mixer that
    // looked fine. (Not in the second or two in which Sluice starts and connects.)
    readonly property bool soundAway: !soundRuns && engineLive.running === false
    property bool stoppedShown: demoStopped
    Timer { interval: 2500; running: win.soundAway; onTriggered: win.stoppedShown = true }
    onSoundAwayChanged: if (!soundAway) stoppedShown = false
    // (0.16.0-beta.16) What is wrong at this moment and can be put right: [{id, title, detail, button, …}]. The line at the bottom said
    // "Everything's working" by the crackles alone, with no microphone chosen, or with OBS on the wrong copy of it, and a
    // message about it was gone for good after 30 seconds. These stay until they are right.
    property var fixes: []
    property var setup: ({})                // (app_setup(): what plays, what records, and what OBS gets)
    property string demoFix: ""             // (the drawing test's: "one" or "two")
    readonly property var obsGets: mixer.demo ? (demoFix !== "" ? { mic: false, all: false, some: true } : { mic: true, all: true, some: false }) : setup.obs_gets || ({})
    readonly property string obsMicName: "Sluice: " + (micChannel ? micChannel.label : "Mic") + " for OBS"
    function readSetup() { if (!mixer.demo) { setup = JSON.parse(mixer.app_setup() || "{}"); lookForFixes() } }
    function lookForFixes() {
        var out = []
        var wrongMic = { id: "obsmic", title: "OBS has the wrong copy of your mic", detail: "Muting My stream does not mute you there. It needs “" + obsMicName + "”.", button: "Switch it" }
        if (mixer.demo) {
            if (demoFix !== "") out.push(wrongMic)
            if (demoFix === "two") out.push({ id: "unheard", title: "OBS does not record Block Builder", detail: "It plays on System, which has no source in OBS. Your viewers do not hear it.", button: "Put it on Game", app: "block builder", to: "game", leave: true })
        }
        if (micChannel === null && channelIds.indexOf("mic") >= 0 && stripInfo("mic").empty) out.push({ id: "nomic", title: "No microphone is chosen", detail: "Nobody hears you.", button: "Choose a mic" })
        if (soundRuns && !mixer.demo) {
            if (micSilent && !micMuted) out.push({ id: "silent", title: "Your mic sends no sound at all", detail: "Is it plugged in, or muted on the device itself?", button: "Choose a mic" })
            ;(setup.problems || []).forEach(function(p) {
                var token = (p.button || [])[1] || ""
                if (token === "obsmic:") out.push(wrongMic)
                else if (p.title === "Recorded twice") out.push({ id: "twice", title: "Something is recorded twice", detail: p.detail, button: "Show me" })
                else if (!p.chosen) out.push({ id: "app", title: p.title, detail: p.detail, button: "Show me" })
            })
            if (obs.status === "wrong-password") out.push({ id: "password", title: "OBS needs its password", detail: "OBS did not take the password in its own settings.", button: "Set up OBS" })
            unheardGames().forEach(function(g) {
                out.push({ id: "unheard", title: "OBS does not record " + g.name, detail: "It plays on " + g.on + ", which has no source in OBS. Your viewers do not hear it.", button: g.to ? "Put it on " + g.toName : "Show me", app: g.key, to: g.to, leave: true })
            })
        }
        if (JSON.stringify(out) !== JSON.stringify(fixes)) fixes = out
        if (notice.visible && notice.until !== "" && notice.until !== "muted" && !out.some(function(f) { return f.id === notice.until })) notice.visible = false
        if (!out.length && fixList.visible) fixList.close()
    }
    Timer { interval: 1000; repeat: true; running: mixer.snapshot === "" || mixer.demo; triggeredOnStart: true; onTriggered: win.lookForFixes() }
    function fix(f) {
        if (f.id === "obsmic") win.say(win.switchObsMic())
        else if (f.id === "nomic" || f.id === "silent") dialogs.openInputs(win.micChannel || win.channelById("mic"))
        else if (f.id === "password") win.act("obs")
        else if (f.id === "unheard" && f.to) win.edit("assign_app", [f.app, f.to])
        else win.act("apps")
    }
    function leaveFix(f) { mixer.edit("mark_seen", JSON.stringify([f.id + ":" + f.app])); lookForFixes() }
    function openFixes() { fixList.open() }
    // (0.16.0-beta.16) said in the window, and by the desktop as well when you are somewhere else: in the tray, or behind a game
    // (`quietly`: by the desktop only when the window is hidden)
    // `about`: what is wrong, as in fixes, or "muted": the message goes once that is right again
    function tellAnywhere(about, words, act, look, quietly) {
        if (looking()) { notice.show(words, act, "", [], "", look); notice.until = about }
        if (!(looking() && (win.active || quietly)) && tray.up) tray.item.tell("Sluice", words.replace(/\.?\n/, ". ").replace(/([^.?!])$/, "$1."))
    }
    // (0.16.0-beta.18) What your viewers hear right now, for the line at the bottom: only what OBS records, in the scene that is live,
    // and mutes nowhere, neither here nor in OBS. {known, live, lead, list, you}
    property var viewers: ({ known: false })
    property var playedAt: ({})             // channel → when something last played on it, for your stream
    function lookAtViewers() {
        var v = whatViewersHear()
        if (JSON.stringify(v) !== JSON.stringify(viewers)) viewers = v
    }
    function whatViewersHear() {
        if (!soundRuns) return { known: false }
        var records = engineLive.obs_records || [], all = false, you = false, solo = {}, seen = false, sources = obs.status === "connected" ? obs.sources || [] : []
        var take = function(name, output) {
            var d = name.replace(/\.monitor$/, ""), m = /^sluice_solo_(.+?)(_mic)?$/.exec(d)
            if (d === "default") { if (output) { if (win.settings.obs_desktop_auto === false) solo.desktop = true; else all = true } else you = true }
            else if (d === "sluice_stream" || d === "sluice_stream_mic") { all = true; you = true }
            else if (d === "sluice_obs_desktop") all = true
            else if (d === "sluice_desktop") { if (win.settings.obs_desktop_auto === false) solo.desktop = true; else all = true }
            else if (d === "sluice_obs_mic") you = true
            else if (m) { if (micChannel && m[1] === micChannel.id) you = true; else solo[m[1]] = true }
            else return
            seen = true
        }
        if (mixer.demo) { all = true; you = true; seen = true }
        else if (sources.some(function(s) { return /^(sluice_|default$)/.test(s.device || "") })) {
            seen = true
            sources.forEach(function(s) { if (s.device && !s.muted && !s.away && (s.volume_db === undefined || s.volume_db > -60)) take(s.device, /output/.test(s.kind || "")) })
        } else records.forEach(function(r) { take(r, true) })
        if (!seen) return { known: false }
        var off = !!(mixById("stream") || {}).mute
        you = you && !off && !!micChannel && !micMuted && !(micChannel.mutes && micChannel.mutes.stream)
        var now = Date.now(), names = off ? [] : channels.filter(function(c) {
            if (micChannel && c.id === micChannel.id || !(all || solo[c.id]) || c.mutes && c.mutes.stream) return false
            return mixer.demo ? (c.apps || []).length > 0 : now - (playedAt[c.id] || 0) < 8000
        }).map(function(c) { return c.label })
        if (names.length > 4) names = names.slice(0, 3).concat([(names.length - 3) + " more"])
        if (you) names.unshift("you")
        var list = names.length < 2 ? names.join("") : names.slice(0, -1).join(", ") + " and " + names[names.length - 1]
        return { known: true, live: airState !== "", you: you,
                 lead: airState === "recording" ? "The recording gets" : airState === "streaming" ? "Your viewers hear" : "Your viewers will hear",
                 list: (list || "nothing right now") + (list && !you && micChannel ? ", not you" : "") }
    }
    // how long you have been live, "1:24:10"
    readonly property string liveFor: {
        var t = obs.live_seconds || 0, two = function(n) { return (n < 10 ? "0" : "") + n }
        return airState === "" ? "" : (t >= 3600 ? Math.floor(t / 3600) + ":" + two(Math.floor(t / 60) % 60) : Math.floor(t / 60)) + ":" + two(t % 60)
    }
    readonly property int bannerHeight: stoppedShown ? Math.max(44, Theme.px(40)) : 0
    // (0.16.0-beta.16) a message has a row of its own, above the mixer: it lay over the names of the channels it asked about. The
    // mixer does not move under a level you are holding, nor in a window too low for both.
    readonly property int noticeWanted: notice.visible && height - top.height - bannerHeight - notice.height - 54 > 280 ? notice.height + 12 : 0
    property int noticeSpace: 0
    function makeRoom() { if (heldChannel === "") noticeSpace = noticeWanted }
    onNoticeWantedChanged: makeRoom()
    onHeldChannelChanged: makeRoom()
    Behavior on noticeSpace { enabled: !Theme.reduce && mixer.snapshot === ""; NumberAnimation { duration: 140; easing.type: Easing.OutCubic } }
    readonly property string healthIcon: !soundRuns ? (engineLive.running === undefined ? "activity" : "circle-x") : fixes.length ? "triangle-alert" : !health.state || health.state === "ok" ? "circle-check" : "triangle-alert"
    readonly property color healthColor: !soundRuns ? (engineLive.running === undefined ? Theme.dim : Theme.stream) : health.state === "bad" && !fixes.length ? Theme.stream : fixes.length || health.state === "crackle" ? Theme.yellow : Theme.green
    readonly property string healthTitle: !soundRuns ? (engineLive.running === undefined ? "Starting" : "No sound") : fixes.length === 1 ? fixes[0].title : fixes.length ? fixes.length + " things to fix" : !health.state || health.state === "ok" ? "Everything's working" : health.state === "bad" ? "Many crackles" : "A few crackles"
    readonly property string healthLine: {
        var h = health, parts = []
        if (!soundRuns) return "No sound goes through Sluice right now. It tries again by itself."
        if (h.state && h.state !== "ok") parts.push((h.minute || 0) + " in the last minute" + (h.last ? ", the last one " + h.last : ""))
        parts.push((h.delay || "–") + " delay", h.quality || "–")
        if (!h.state || h.state === "ok") parts.push(h.total ? h.total + " crackles since it started" : "no crackles")
        if (lastCheckWords) parts.push("setup checked " + lastCheckWords)
        return parts.join(", ")
    }

    // keys (F1 lists them)
    // (0.16.0-beta.12: not over a dialog, where what the search did happened out of sight behind it. On air gives way.)
    readonly property bool freeToGo: Theme.openDialogs === 0 || shown(onAirLoader)
    Shortcut { sequence: "Ctrl+K"; enabled: search.visible || win.freeToGo; onActivated: { if (search.visible) search.close(); else { if (win.shown(onAirLoader)) onAirLoader.item.close(); search.open() } } }
    Shortcut { sequence: "Ctrl+M"; context: Qt.ApplicationShortcut; onActivated: win.setMicMuted(!win.micMuted) }
    Shortcut { sequence: "Ctrl+,"; enabled: win.freeToGo && !search.visible; onActivated: win.tab = win.tab === 1 ? 0 : 1 }
    Shortcut { sequence: "Ctrl+H"; onActivated: win.toggleHear() }
    Shortcut { sequence: "Ctrl+Shift+G"; onActivated: win.say(mixer.mark_glitch()) }
    Shortcut { sequence: "F11"; onActivated: win.toggleFullScreen() }
    Shortcut { sequence: "F1"; onActivated: win.showShortcuts() }
    Shortcut { sequence: "Ctrl+Shift+O"; onActivated: win.toggleOnAir() }
    Shortcut { sequence: "Ctrl+Q"; onActivated: Qt.quit() }
    // M mutes the chosen channel for you, B (and Shift+M, as before) on your stream, L moves the two together
    readonly property bool mixing: tab === 0 && !search.visible && selected !== "" && Theme.openDialogs === 0
    Shortcut { sequence: "M"; enabled: win.mixing; onActivated: win.flipMute("monitor") }
    Shortcut { sequence: "Shift+M"; enabled: win.mixing; onActivated: win.flipMute("stream") }
    Shortcut { sequence: "B"; enabled: win.mixing; onActivated: win.flipMute("stream") }
    Shortcut { sequence: "L"; enabled: win.mixing; onActivated: win.flipLink() }
    // (an open dialog takes Escape itself before a window shortcut sees it)
    Shortcut { sequence: "Escape"; enabled: (win.tuning !== "" || win.panelOpen) && !search.visible && Theme.openDialogs === 0; onActivated: { if (win.panelOpen) win.panelOpen = false; else win.closeTuning() } }
    function setMicMuted(on) { if (mixer.demo) demoMuted = on; else mixer.set_mic_muted(on) }

    property int appsAttention: 0
    function countAttention() {
        if (mixer.demo) { appsAttention = 1; return }
        readSetup()
        var a = setup
        appsAttention = (a.problems || []).length + (a.cards || []).filter(function(c) { return c.status && c.status.ok === false }).length
    }
    Timer { interval: 10000; repeat: true; running: win.visible && win.visibility !== Window.Minimized; triggeredOnStart: true; onTriggered: win.countAttention() }
    // (0.16.0-beta.16: often while something is to be fixed, or while what OBS gets is on the screen)
    Timer { interval: 2000; repeat: true; triggeredOnStart: true; running: !mixer.demo && win.soundRuns && (win.fixes.length > 0 || win.shown(onAirLoader) || (firstRun.visible && firstRun.step === 3)); onTriggered: win.readSetup() }
    property bool hearing: false
    function toggleHear() {
        var on = !mixer.hear_broadcast()
        mixer.set_hear_broadcast(on)
        hearing = on
        notice.show(on ? "Your headphones now play what your stream gets.\nCtrl+H, or the line at the bottom, goes back" : "Your headphones play your own mix again.", "", "", [], "", ["headphones"])
    }
    function toggleFullScreen() { if (win.visibility === Window.FullScreen) win.showNormal(); else win.showFullScreen() }
    function say(text) { textDialog.title = "Sluice"; textDialog.plain = true; textDialog.notes = text; textDialog.open() }
    function showShortcuts() { lazy(shortcutsLoader).open() }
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
        interval: Theme.frameMs; repeat: true; running: mixer.demo && mixer.snapshot === "" && (win.showingSound || liveBar.up)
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
        if (selected === "") selected = micChannel ? micChannel.id : (channelIds[0] || "output")
        if (mixer.demo) { levels = demoLevels(0.6); keepDevices(demoDevices); obs = { status: "connected", version: "33.0", streaming: true, live_seconds: 5050 } }
        var at = mixer.snapshot_view.split("@")[1]
        if (at) { var wh = at.split("x"); win.width = parseInt(wh[0]); win.height = parseInt(wh[1]) }
        if (mixer.snapshot === "" && (win.settings.hints_seen || []).indexOf("firstrun") < 0 && !mixer.demo) firstRun.open()
    }

    // OBS, once a second (the top bar's On air, Output's "connected"). (0.16.0-beta.16: in the tray too, every two. It stopped there, so
    // Sluice started in the tray did not see that OBS had lost its sound, nor that you were live.)
    property var obs: ({})
    Timer {
        interval: win.showingSound || liveBar.up ? 1000 : 2000; repeat: true; running: !mixer.demo
        triggeredOnStart: true
        onTriggered: win.obs = JSON.parse(mixer.obs_state() || "{}")
    }
    readonly property string airState: obs.status === "connected" ? (obs.streaming ? "streaming" : obs.recording ? "recording" : "") : ""

    Item {   // everything in the window (a snapshot is taken of this)
        id: shell
        readonly property var theWin: win      // (for a dialog with a property of that name)
        anchors.fill: parent
        Rectangle { anchors.fill: parent; color: Theme.bg }
        Canvas {   // the light at the top
            width: parent.width; height: Math.min(240, parent.height)
            onWidthChanged: requestPaint()
            onPaint: {
                var g = getContext("2d"); g.reset()
                g.translate(width * 0.4, -60); g.scale(Math.max(400, Math.min(900, width * 0.55)), 208)
                var r = g.createRadialGradient(0, 0, 0, 0, 0, 1), c = Theme.glow
                for (var k = 0; k <= 8; k++) r.addColorStop(k / 8, Qt.rgba(c.r, c.g, c.b, 1 - k / 8))
                g.fillStyle = r; g.fillRect(-2, -1, 4, 3)
            }
        }
        TopBar {
            id: top
            width: parent.width
            tab: win.tab
            narrow: win.layout === "rows"
            small: win.width < 960
            update: win.update.state === "available" && win.update.version === (win.settings.skipped_version || "") ? ({}) : win.update
            airState: win.airState; liveFor: win.liveFor; attention: win.fixes.length > 0
            obsStatus: win.obs.status || ""
            demo: mixer.demo
            onTabChosen: function(i) { win.tab = i }
            onSearchAsked: search.open()
            onOpenOnAir: win.toggleOnAir()
            onUpdateClicked: { win.tab = 1; settingsPage.section = 3 }
            onDemoClicked: demoDialog.open()
        }
        Item {
            id: area
            y: top.height + win.bannerHeight + win.noticeSpace; width: parent.width - (sidePanel.docked ? sidePanel.width : 0)
            height: parent.height - y - statusBar.height
            MixerPage {
                id: mixerPage
                anchors.fill: parent
                visible: win.tab === 0 && win.layout !== "rows" && win.tuning === ""
                win: win
                onOpened: win.panelOpen = true
            }
            RowPage {
                anchors.fill: parent
                visible: win.tab === 0 && win.layout === "rows" && win.tuning === ""
                win: win
                onOpened: win.panelOpen = true
            }
            Loader {
                id: tuneLoader
                anchors.fill: parent
                active: win.tuning !== "" && win.tab === 0
                sourceComponent: Component { FineTune {
                    win: self
                    channel: win.channelById(win.tuning)
                    forMic: !win.micChannel || win.tuning === win.micChannel.id
                    onClosed: win.closeTuning()
                    onSoloRequested: function(id) { win.setSolo(id) }
                } }
            }
        }
        SettingsPage {
            id: settingsPage
            y: top.height + win.bannerHeight + win.noticeSpace; width: parent.width; height: parent.height - y - statusBar.height
            visible: win.tab === 1
            win: win
            onAction: function(what) { win.act(what) }
        }
        Rectangle { anchors.fill: area; visible: sidePanel.visible && sidePanel.over; color: "#7008090a"; MouseArea { anchors.fill: parent; onClicked: win.panelOpen = false } }
        SidePanel {
            id: sidePanel
            readonly property bool docked: win.layout === "full" && win.tab === 0
            win: win
            over: !docked
            visible: docked || (win.panelOpen && win.tab === 0)
            width: Math.min(300 * Math.max(1, Theme.textScale * 0.95), win.width)
            x: parent.width - width; y: top.height + win.bannerHeight; height: parent.height - y - statusBar.height
            onClosed: win.panelOpen = false
            onMenuAsked: function(channel, from) {
                cardMenu.asked = channel
                var p = from.mapToItem(shell, from.width, from.height)
                cardMenu.x = Math.max(8, Math.min(shell.width - cardMenu.width - 8, p.x - cardMenu.width))
                cardMenu.y = Math.max(8, Math.min(shell.height - cardMenu.implicitHeight - 8, p.y + 6))
                cardMenu.open()
            }
        }
        StatusBar { id: statusBar; win: win; width: parent.width; y: parent.height - height }
    }
    property alias settingsPage: settingsPage
    function openTuning(channel) { if (channel && tuning !== channel.id) toggleTuning(channel) }
    // (0.16.0-beta.17) with Undo, as it was the one thing in the mixer that could not be taken back
    function removeChannel(c) {
        var at = channels.findIndex(function(x) { return x.id === c.id })
        if (at < 0) return
        var was = JSON.parse(JSON.stringify(channels[at]))
        win.edit("remove_channel", [c.id])
        if (channels.some(function(x) { return x.id === c.id })) return
        // (the panel went on showing it, without a name)
        if (tuning === c.id) closeTuning()
        if (selected === c.id) choose(channels.length ? channels[Math.min(at, channels.length - 1)].id : "output")
        notice.show(c.label + " is removed." + ((c.apps || []).length ? "\nIts apps play on Desktop now" : ""), "Undo", "", [], "", ["trash-2"])
        notice.removed = { channel: was, at: at }
    }
    // (0.16.0-beta.17) once, in a big window: larger text
    Timer {
        interval: 20000; repeat: true
        running: !mixer.demo && mixer.snapshot === "" && win.width >= 2200 && win.height >= 1200 && (win.settings.text_size || "normal") === "normal" && (win.settings.hints_seen || []).indexOf("big-window") < 0
        onTriggered: { if (looking() && win.active && !notice.visible && !firstRun.visible && Theme.openDialogs === 0) { mixer.edit("mark_seen", JSON.stringify(["big-window"])); offerText() } }
    }
    function offerText() { notice.show("Your window is big. Is the text easy to read?\nText size is in Settings › Startup and display", "Make it larger", "", [], "", ["sparkles"]) }
    function toggleTuning(channel) { if (!channel || tuning === channel.id) closeTuning(); else { setSolo(""); tab = 0; panelOpen = false; tuning = channel.id; choose(channel.id) } }
    function closeTuning() { setSolo(""); tuning = "" }
    onSelectedChanged: if (tuning !== "" && selected !== tuning) closeTuning()

    // ---------------------------------------------------------------------------------------------------- the search
    SearchBox { id: search; parent: shell; win: win }
    property alias searchBox: search
    // what it finds: things to do, the channels, every setting
    function searchable() {
        var out = [], mic = micChannel, m = mic && mic.mutes ? mic.mutes : {}
        function add(icon, title, sub, words, run, more) { out.push(Object.assign({ kind: "do", icon: icon, title: title, sub: sub, words: words, run: run }, more || {})) }
        add(micMuted ? "mic" : "mic-off", micMuted ? "Unmute me" : "Mute me everywhere", "Me, my stream and voice chats", "microphone silence", function() { setMicMuted(!micMuted) }, { keys: ["Ctrl", "M"], first: true })
        if (mic && !micMuted) {
            add(m.stream ? "radio" : "radio-off", m.stream ? "Unmute my mic on stream" : "Mute my mic on stream", m.stream ? "" : "Voice chats still hear you", "microphone obs", function() { setMuted(mic.id, "stream", !m.stream) })
            add("message-circle", m.chat ? "Unmute my mic in voice chat" : "Mute my mic in voice chat", m.chat ? "" : "Your stream still hears you", "microphone discord", function() { setMuted(mic.id, "chat", !m.chat) })
            add(m.monitor ? "headphones" : "headphone-off", m.monitor ? "Hear myself" : "Stop hearing myself", "Your own voice in your headphones", "listen microphone monitor", function() { setMuted(mic.id, "monitor", !m.monitor) })
        }
        add("ear", hearing ? "Stop hearing my stream" : "Hear my stream", "What your viewers get, in your headphones", "listen obs", function() { toggleHear() }, { keys: ["Ctrl", "H"], first: true })
        channelIds.concat(["output"]).forEach(function(id) {
            if (mic && id === mic.id) return
            var i = stripInfo(id), n = id === "output" ? "everything" : i.label
            add(i.streamMuted ? "radio" : "radio-off", (i.streamMuted ? "Unmute " : "Mute ") + n + " on stream", i.streamMuted ? "" : "You still hear it", "obs viewers", function() { setMuted(id, "stream", !i.streamMuted) })
            add(i.youMuted ? "headphones" : "headphone-off", (i.youMuted ? "Unmute " : "Mute ") + n + " for me", i.youMuted ? "" : "Your stream still gets it", "headphones", function() { setMuted(id, "monitor", !i.youMuted) })
        })
        add("plus", "Add a channel", "", "new create", function() { addSheetItem.start() }, { first: true })
        add("wand-sparkles", "Tune my mic", "It listens to your room and your voice", "measure noise level", function() { tuneMic() })
        add("sliders-horizontal", "Fine-tune my voice", "Every voice setting", "advanced effects gate compressor equalizer tone", function() { if (mic && tuning !== mic.id) toggleTuning(mic) })
        add("rotate-ccw", "Play back 5 s", "Record five seconds of your mic, then hear them", "hear myself test", function() { choose(mic ? mic.id : ""); tab = 0; hearMyself() })
        add("radio", airState === "" ? "Get ready" : "On air", "What your stream gets, and OBS's sounds", "obs live on air get ready check", function() { lazy(onAirLoader).open() }, { keys: ["Ctrl", "Shift", "O"], first: true })
        add("activity", "Check my setup", "", "diagnose problem", function() { act("check") })
        add("triangle-alert", "Report a problem", "", "bug", function() { act("report") })
        add("keyboard", "Keyboard shortcuts", "", "keys help", function() { showShortcuts() }, { keys: ["F1"], first: true })
        add("power", "Quit Sluice", "Your apps play on, without Sluice", "exit close", function() { Qt.quit() }, { keys: ["Ctrl", "Q"] })
        channelIds.concat(["output"]).forEach(function(id) {
            var i = stripInfo(id)
            out.push({ kind: "channel", icon: i.icon, title: i.label, sub: i.long + ", " + (i.youMuted ? "off" : Theme.levelText(levelSaved(id, "monitor"))), words: id === "output" ? "headphones speakers master volume" : (channelById(id).apps || []).map(function(a) { return appNames[a] || a }).join(" "), first: true,
                       run: function() { tab = 0; closeTuning(); choose(id); mixerPage.reveal(id); if (layout !== "full") panelOpen = true } })
        })
        settingsPage.allRows().forEach(function(r) {
            var on = r.row.toggle ? !!r.row.toggle.checked : null
            out.push({ kind: "setting", icon: settingsPage.sections[r.section][1], title: r.name, sub: settingsPage.sections[r.section][0], words: r.words + " " + r.note, state: on, stays: on !== null,
                       run: on !== null ? function() { r.row.toggle.toggle(); r.row.toggle.toggled() } : function() { tab = 1; settingsPage.goTo(r.row, r.section) } })
        })
        return out
    }
    // one part of the voice heard alone (the ear in Fine-tune); said in the line at the bottom while it is on
    property string solo: ""
    readonly property var effectWords: ({ noise_gate: "Gate", noise_reducer: "Noise removal", echo_reducer: "Room echo", highpass: "Cut low rumble", eq: "Tone", deesser: "Soften S sounds", compressor: "Even out", gain: "Input level" })
    readonly property string soloName: {
        var c = tuning !== "" ? channelById(tuning) : null, e = c ? (c.effects || []).find(function(x) { return x.id === solo }) : null
        var names = { noise_gate: "the gate", noise_reducer: "Noise removal", echo_reducer: "Room echo", highpass: "Cut low rumble", eq: "Tone", deesser: "Soften S sounds", compressor: "Even out", limiter: "the limit", gain: "Input level" }
        return e ? (names[e.type] || e.type) : ""
    }
    function setSolo(id) {
        if (id === "" && solo === "") return
        solo = id
        if (tuning !== "") mixer.set_preview(tuning, id ? "solo:" + id : "")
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
    property bool hearStream: false         // (0.16.0-beta.18) it is your stream that is played back, not your mic alone
    property real hearPeak: -90
    // Play what my viewers would hear: five seconds of your stream, then in your headphones
    function playStream() {
        if (hearState === "idle" && (mixById("stream") || {}).mute) { say("Your stream is muted, so there is nothing to hear. Unmute it, then try again."); return }
        var why = mixer.hear_stream()
        if (why) { say(why); return }
        if (hearState === "idle") { hearStream = true; hearPeak = -90 }
        hearState = "recording"; hearPoll.start()
    }
    function hearMyself() {
        if (!micChannel) return
        // (0.16.0-beta.2: a muted mic recorded five seconds of silence, with no word why)
        if (win.micMuted && hearState === "idle") { say("Your microphone is muted, so there is nothing to hear. Unmute it (Ctrl+M), then try again."); return }
        var why = mixer.hear_myself(micChannel.id)
        if (why) { say(why); return }
        hearStream = false
        hearState = "recording"; hearPoll.start()
    }
    Timer {
        id: hearPoll; interval: 250; repeat: true
        onTriggered: {
            var st = JSON.parse(mixer.hear_myself_state() || "{}")
            win.hearState = st.state || "idle"
            if (win.hearState === "recording") win.hearPeak = Math.max(win.hearPeak, ((win.levels.__mixes || {}).stream || -90))
            if (st.error) win.say((win.hearStream ? "Your stream could not be played back: " : "Play back 5 s could not finish: ") + st.error)
            else if (win.hearState === "playing" && win.hearStream && win.hearPeak <= -60) {
                mixer.hear_stream()     // (stops it)
                win.say("There was no sound on your stream in those five seconds. Talk, or play something, then try again.")
            }
            if (win.hearState === "idle") stop()
        }
    }

    Rectangle {   // no sound goes through (0.16.0-beta.13)
        visible: win.stoppedShown
        parent: shell; z: 40
        y: top.height; width: parent.width; height: win.bannerHeight
        color: "#3a1f1e"
        Accessible.role: Accessible.AlertMessage
        Accessible.name: stoppedWords.text
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.stream }
        Icon { x: 18; anchors.verticalCenter: parent.verticalCenter; name: "circle-x"; size: 18; color: Theme.stream }
        Words {
            id: stoppedWords
            x: 26 + Theme.px(20); anchors.verticalCenter: parent.verticalCenter; width: stoppedCheck.x - x - 12; elide: Text.ElideRight; weight: 1
            text: win.width < 1000 ? "No sound: PipeWire stopped" : "No sound goes through Sluice: the sound system (PipeWire) stopped. Sluice connects again by itself."
        }
        HudButton { id: stoppedCheck; anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; height: Theme.px(28); text: win.width < 480 ? "Check" : "Check my setup"; onClicked: win.act("check"); Accessible.name: "Check my setup" }
    }
    Rectangle {   // a problem with the settings, said plainly
        visible: mixer.problem !== ""
        parent: shell; z: 60
        anchors.bottom: parent.bottom; width: parent.width; height: 44
        color: Theme.stream
        Words { x: 18; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 120; elide: Text.ElideRight; text: mixer.problem; color: Theme.ink; weight: 1 }
        // (0.16.0-beta.12: only when they could not be read. When a save failed it was offered too, and would have reset them)
        HudButton { visible: mixer.demo; anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; height: 28; text: "Reset"; onClicked: demoDialog.open() }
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
            if (fresh.length) notice.show(fresh[0][0] + " now uses your Sluice mic.\nIt gets your voice settings and your mutes", "Undo", fresh[0][0], [], "", ["message-circle"])
        }
        movesSeen = total
        var newNotices = (l.notices || []).filter(function(n) { return noticesSeen.indexOf(n) < 0 })
        if (newNotices.length) { tellAnywhere("twice", newNotices[0], "Show me", ["triangle-alert", Theme.yellow]); readSetup() }
        else if (noticesSeen.length && !(l.notices || []).length) readSetup()
        noticesSeen = l.notices || []
        sameGame(l.same_game)
        var recent = rememberApps(l.apps || [])
        if (!newNotices.length) askAboutDesktop(recent)
        watchObs(l)
    }
    // --- OBS and Sluice's devices (0.16.0-beta.15)
    property bool toldObsMic: false
    property bool obsMicWas: false
    readonly property bool obsMicShown: notice.visible && notice.action === "Switch it"   // (the others wait)
    property var obsLostSince: ({})     // OBS's source → since when it records nothing, though its device is there
    property var obsOpened: ({})        // → opened again already (once: OBS may have it otherwise for a reason)
    property var toldUnheard: ({})
    readonly property bool obsOpen: win.obs.status === "connected" || !!engineLive.obs_open
    function watchObs(l) {
        if (!!l.obs_mic !== obsMicWas) { obsMicWas = !!l.obs_mic; readSetup() }
        if (!l.obs_mic) toldObsMic = false
        else if (!toldObsMic && !(notice.visible && notice.choices.length)) {   // (your viewers may hear you muted: before the other messages)
            toldObsMic = true
            tellAnywhere("obsmic", "OBS has the wrong copy of your mic.\nMuting My stream does not mute you there. It needs “" + obsMicName + "”", "Switch it", ["triangle-alert", Theme.yellow])
        }
        if (win.obs.status !== "connected" || !l.running) { obsLostSince = {}; obsOpened = {}; return }
        var records = l.obs_records || [], now = Date.now(), since = {}, lost = []
        ;(win.obs.sources || []).forEach(function(s) {
            var device = (s.device || "").replace(/\.monitor$/, "")
            if ((s.kind || "").indexOf("pulse_") !== 0 || device.indexOf("sluice_") !== 0 || records.indexOf(device) >= 0) return
            since[s.name] = obsLostSince[s.name] || now
            if (now - since[s.name] > 6000 && !obsOpened[s.name]) lost.push(s.name)
        })
        obsLostSince = since
        if (lost.length) {
            var done = Object.assign({}, obsOpened)
            lost.forEach(function(n) { done[n] = true })
            obsOpened = done
            mixer.obs_open_again(JSON.stringify(lost))
        }
        if (!notice.visible) sayUnheard()
    }
    // What to say after OBS's microphone was switched, or could not be
    function switchObsMic() {
        return mixer.obs_use_its_mic() > 0 ? "Done: OBS has its own copy of your mic now. If it is quieter than before, raise it in OBS."
            : "Sluice is not connected to OBS, so please do it there: your mic source's properties › Device › " + obsMicName + "."
    }
    // A game on a channel that OBS, set up with a source for each channel, does not record: your viewers do not hear it
    // (0.16.0-beta.16: all of them, for as long as they play so. "Leave it" writes one down as meant so.)
    function unheardGames() {
        var l = engineLive, records = l.obs_records || []
        var solo = function(id) { return "sluice_solo_" + id + "_mic" }
        if (win.obs.status !== "connected") return []
        if (!records.some(function(r) { return r.indexOf("sluice_solo_") === 0 }) || records.some(function(r) { return ["sluice_stream", "sluice_stream_mic", "sluice_desktop", "sluice_obs_desktop"].indexOf(r) >= 0 })) return []
        var seen = win.settings.hints_seen || [], had = {}
        return (l.apps || []).map(function(a) {
            var key = a[0], id = (l.on_channel || {})[key]
            if (!id || had[key] || (l.games || []).indexOf(key) < 0 || records.indexOf(solo(id)) >= 0 || seen.indexOf("unheard:" + key) >= 0) return null
            had[key] = true
            var c = win.channelById(id), to = win.channels.find(function(x) { return x.id === "game" && records.indexOf(solo(x.id)) >= 0 })
            return { key: key, name: a[1], on: c ? c.label : id, to: to ? to.id : "", toName: to ? to.label : "" }
        }).filter(function(g) { return g !== null })
    }
    function sayUnheard() {
        var g = unheardGames().find(function(x) { return !toldUnheard[x.key] })
        if (!g) return
        var told = Object.assign({}, toldUnheard); told[g.key] = true; toldUnheard = told
        tellAnywhere("unheard", "OBS does not record " + g.name + ".\nIt plays on " + g.on + ", which has no source in OBS", g.to ? "Put it on " + g.toName : "Show me", ["radio", Theme.yellow])
        notice.about = [g.key, g.to]
    }
    function onAChannel(key, name) {
        var k = key.toLowerCase(), n = (name || "").toLowerCase()
        // (0.16.0-beta.10: a game from Epic, Lutris or Bottles plays under its program's name, not the one its channel holds)
        var known = appAliases[k] || appAliases[n] || ""
        if ((engineLive.on_channel || {})[key]) return true
        return win.channels.some(function(c) { return (c.apps || []).some(function(a) { a = a.toLowerCase(); return a === k || a === n || (known !== "" && a === known) }) })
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
        notice.show("Where should " + (name || key).replace(/ — .*$/, "") + " play?\nIt just started on Desktop. Sluice asks once.", "", key, choices, guessChannel(key, name))
    }
    // (0.16.0-beta.2) talking, for the tray: the mic after its voice settings, whatever its Stream ring does (it went by the
    // Stream mix, so with the mic off the stream it never went green), and held 0.6 s after the last sound, so it does
    // not flip with every syllable
    property bool talkingNow: false
    property real talkingUntil: 0
    property real micHeardAt: 0         // (0.16.0-beta.18, for Get ready: when you last spoke, and how loud you were)
    property real micLoudAt: 0
    property real micLoud: -90
    function watchTalking(outDb) {
        var now = Date.now()
        if (outDb !== undefined && outDb > -40) {
            micHeardAt = now
            if (outDb > micLoud || now - micLoudAt > 4000) { micLoud = outDb; micLoudAt = now }
        }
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
    property bool micSilent: false      // (0.16.0-beta.16: for as long as it is so)
    property real silentToldAt: 0   // (for the bug report)
    function watchSilentMic(inDb) {
        if (win.micMuted || inDb === undefined || mixer.demo || mixer.snapshot !== "") { silentSince = 0; micSilent = false; return }
        if (!noSound(inDb)) { silentSince = 0; toldSilent = false; micSilent = false; return }
        if (!silentSince) { silentSince = Date.now(); return }
        if (Date.now() - silentSince < 10000) return
        micSilent = true
        if (toldSilent || obsMicShown) return
        toldSilent = true
        silentToldAt = Date.now()
        tellAnywhere("silent", "Your mic sends no sound at all.\nIs it plugged in, or muted on the device itself?", "Choose a mic", ["mic", Theme.yellow], true)   // (you may have muted it there yourself)
    }
    // (0.16.0-beta.6) the first time Listen is turned on: why it sounds a little late
    function listenTurnedOn() {
        if ((win.settings.hints_seen || []).indexOf("listen-note") >= 0 || mixer.snapshot !== "") return
        mixer.edit("mark_seen", JSON.stringify(["listen-note"]))
        notice.show("You now hear yourself, a little late.\nThe sound goes through Sluice first. Most people turn this on only to check", "", "", [], "", ["headphones"])
    }
    // talking while your microphone is muted: said once each time it is muted, after 1.5 s of voice
    property real talkingSince: 0
    property string toldMuted: ""        // how it was muted when it was said
    // (0.16.0-beta.16: also while you are live, or recording, with your microphone muted for your viewers only. It was said for
    // Mute me everywhere alone.)
    readonly property bool wholeStreamMuted: !!(mixById("stream") || {}).mute
    readonly property string mutedFor: win.micMuted ? "everyone" : airState === "" || !micChannel ? "" : wholeStreamMuted ? "stream" : micChannel.mutes && micChannel.mutes.stream ? "viewers" : ""
    function watchMutedTalk(inDb) {
        if (mutedFor === "" || inDb === undefined || win.settings.warn_talking_muted === false) { talkingSince = 0; toldMuted = ""; if (notice.visible && notice.until === "muted" && mutedFor === "") notice.visible = false; return }
        if (inDb > -30) {
            if (!talkingSince) talkingSince = Date.now()
            else if (toldMuted !== mutedFor && !obsMicShown && Date.now() - talkingSince > 1500) {
                toldMuted = mutedFor
                var who = airState === "recording" ? "You're talking, but the recording doesn't get it." : "You're talking, but your viewers can't hear you."
                if (mutedFor === "everyone") tellAnywhere("muted", "You're talking, but your mic is muted." + (looking() ? "" : "\nCtrl+M or the tray's menu unmutes it"), "Unmute", ["mic-off", Theme.stream])
                else if (mutedFor === "stream") tellAnywhere("muted", who + "\nYour whole stream is muted", "Unmute stream", ["mic-off", Theme.stream])
                else tellAnywhere("muted", who + "\nYour mic is muted on stream", "Unmute on stream", ["mic-off", Theme.stream])
            }
        } else if (inDb < -45) talkingSince = 0
    }
    Rectangle {   // the whole of a name that is cut short (0.16.0-beta.13)
        id: tipBox
        parent: shell; z: 200
        property bool ready: false
        readonly property var over: Theme.tipOver
        onOverChanged: { ready = false; if (over) tipWait.restart(); else tipWait.stop() }
        Timer { id: tipWait; interval: 450; onTriggered: { if (!tipBox.over) return; var p = tipBox.over.mapToItem(shell, 0, 0); tipBox.x = Math.max(8, Math.min(shell.width - tipBox.width - 8, p.x + tipBox.over.width / 2 - tipBox.width / 2)); tipBox.y = p.y + tipBox.over.height + 6 + tipBox.height > shell.height ? p.y - tipBox.height - 6 : p.y + tipBox.over.height + 6; tipBox.ready = true } }
        visible: ready && over !== null && over.visible
        width: tipWords.width + 20; height: tipWords.height + 12
        radius: 8; color: Theme.sheet; border.color: Theme.edge
        Text { id: tipWords; x: 10; y: 6; width: Math.min(implicitWidth, shell.width - 40); text: Theme.tip; textFormat: Text.PlainText; wrapMode: Text.WrapAtWordBoundaryOrAnywhere; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(12.5) }
    }
    Notice {
        id: notice
        parent: shell
        z: 50
        win: win
        // (0.16.0-beta.13: at the top of the mixer. At the bottom right it covered the voice settings and Output's mutes)
        room: parent.width - (sidePanel.docked ? sidePanel.width : 0)
        x: (room - width) / 2; y: top.height + win.bannerHeight + 8
        onChose: function(channel) { if (channel !== "") win.edit("assign_app", [app, channel]); win.answered(app, channel); visible = false }
        onLater: { win.putOff(app); visible = false }
        onActed: {
            if (action === "Undo" && app) {
                var skip = (win.settings.mic_auto_skip || []).slice()
                var key = app.toLowerCase()
                if (skip.indexOf(key) < 0) skip.push(key)
                mixer.choose_setting("mic_auto_skip", JSON.stringify(skip))
            } else if (action === "Undo" && removed) {
                win.edit("restore_channel", [removed.channel, removed.at])
                win.choose(removed.channel.id)
            } else if (action === "Undo") win.undoTune(undo)
            else if (action === "Make it larger") mixer.choose_setting("text_size", "\"large\"")
            else if (action === "Unmute") win.setMicMuted(false)
            else if (action === "Unmute on stream") { if (win.micChannel) win.setMuted(win.micChannel.id, "stream", false) }
            else if (action === "Unmute stream") win.setMuted("output", "stream", false)
            else if (action === "Switch it") { visible = false; win.say(win.switchObsMic()); return }
            else if (about.length && about[1]) win.edit("assign_app", about)
            else if (action === "Choose a mic") { if (win.micChannel) dialogs.openInputs(win.micChannel) }
            else win.act("apps")
            visible = false
        }
    }
    FixList { id: fixList; parent: shell; win: self; x: 10; y: shell.height - statusBar.height - height - 6 }
    // what Settings, the search and the messages ask for
    property string lastCheckWords: ""
    property real lastCheckAt: 0
    Timer { interval: 30000; repeat: true; running: win.lastCheckAt > 0; onTriggered: win.lastCheckWords = win.agoWords(win.lastCheckAt) }
    function agoWords(t) { var m = Math.round((Date.now() - t) / 60000); return m < 1 ? "just now" : m === 1 ? "a minute ago" : m + " minutes ago" }
    function act(what) {
        if (what === "apps") lazy(appSetupLoader).start()
        else if (what === "obs") lazy(appSetupLoader).start("obs")
        else if (what === "firstrun") firstRun.open()
        else if (what === "whatsnew") { var w = lazy(whatsNewLoader); w.show(mixer) }
        else if (what === "shortcuts") win.showShortcuts()
        else if (what === "check") {
            textDialog.title = "Setup check"; textDialog.plain = false; textDialog.notes = win.setupText(mixer.cli(JSON.stringify(["--diagnose"]))); textDialog.open()
            lastCheckAt = Date.now(); lastCheckWords = "just now"
        }
        else if (what === "glitch") win.say(mixer.mark_glitch())
        // (0.16.0-beta.15) OBS loses every device of Sluice's while it restarts
        else if (what === "restart") { if (win.obsOpen) restartDialog.open(); else mixer.restart() }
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
        var lines = ["window " + win.width + "×" + win.height + ", layout " + win.layout + " (full: the panel beside the mixer; compact: over it; rows), showing " + (win.tab === 1 ? "Settings › " + settingsPage.sections[settingsPage.section][0] : win.tuning !== "" ? "Fine-tune for " + win.tuning : "the mixer") + ", chosen " + (win.selected || "nothing")]
        if (win.layout !== "rows")
            lines.push("mixer: " + mixerPage.showing + " of " + mixerPage.count + " channels between the mic and Output show without scrolling, each " + mixerPage.stripW + " px wide")
        lines.push("microphone muted: everywhere " + (win.micMuted ? "yes" : "no") + "; on its own: " + ["monitor", "stream", "chat"].map(function(w) { return (w === "monitor" ? "for you " : w === "stream" ? "on stream " : "in voice chats ") + (win.micChannel && win.micChannel.mutes && win.micChannel.mutes[w] ? "yes" : "no") }).join(", "))
        lines.push("to fix now: " + (win.fixes.length ? win.fixes.map(function(f) { return f.title }).join("; ") : "nothing"))
        lines.push("hearing one part of the voice only: " + (win.solo ? win.soloName : "no"))
        lines.push("icons: " + (Theme.iconFamily !== "" ? "loaded" : "NOT LOADED (the icon font is missing)"))
        lines.push("setup check " + (lastCheckAt ? "run " + agoWords(lastCheckAt) : "not run in this session"))
        var later = Object.keys(win.askLater).filter(function(k) { return Date.now() < win.askLater[k] })
        lines.push("new apps: " + (notice.visible && notice.choices.length ? "asking about " + notice.app + " now" : "nothing being asked")
                   + "; put off this session: " + (later.length ? later.join(", ") : "none")
                   + "; answered this session: " + (win.appsAnswered.length ? win.appsAnswered.join(", ") : "none")
                   + "; placed by themselves this session: " + (win.appsPlaced.length ? win.appsPlaced.join(", ") : "none"))
        // (0.16.0-beta.6) each channel's level as the report was made, as the meters show it: a meter that does not go
        // empty says which channel and how loud
        lines.push("levels now (You / Stream, after each channel's level): " + (win.channels.length ? win.channels.map(function(c) {
            var d = win.levelDbs[c.id] || {}
            var word = function(v) { return v === undefined ? "?" : v <= -89 ? "silent" : v + " dB" + (v <= Theme.meterFloorDb ? " (meter empty)" : "") }
            return c.id + " " + word(d.monitor) + " / " + word(d.stream)
        }).join("; ") : "no channels"))
        // (0.16.0-beta.7) what comes in from the microphone, before its effects: "mic silent" above can be the gate at work
        var into = win.levels.__in
        lines.push("microphone input now, before its effects: " + (into === undefined ? "?" : noSound(into) ? "no sound at all" : Math.round(into) + " dB"))
        // (0.16.0-beta.5) the warning about a microphone that sends nothing at all
        lines.push("silent microphone warning: " + (silentToldAt ? "said " + agoWords(silentToldAt) : "not said this session")
                   + (silentSince ? "; silent now for " + Math.round((Date.now() - silentSince) / 1000) + " s" : ""))
        lines.push("tray: " + (tray.up ? tray.item.state + (tray.item.dot ? " with a " + tray.item.dot + " dot" : "") + ", following the panel's light or dark theme" : "not shown (no tray on this desktop, or not started yet)"))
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
            var line = "**" + name + "**: " + said + "  "
            if (m[1] === "FAIL" || m[1] === "MISS") bad.push("✗ " + line)
            else if (m[1] === "OK") good.push("✓ " + line)
            else other.push("○ " + line)
        })
        var out = bad.length ? "**Needs attention**\n\n" + bad.join("\n") + "\n\n" : "**Everything Sluice needs is here.**\n\n"
        out += good.join("\n") + (other.length ? "\n" + other.join("\n") : "")
        if (bad.length) out += "\n\nA command in `this style` goes in a terminal (Konsole, GNOME Terminal…): select it, copy, paste, and press Enter."
        return out
    }
    function raiseWindow() { if (win.visibility === Window.Minimized) win.showNormal(); else win.show(); win.raise(); win.requestActivate() }
    function sourceName(name) {
        for (var i = 0; i < sourceList.length; i++) if (sourceList[i][0] === name) return sourceList[i][1]
        return name
    }
    function toggleOnAir() { if (shown(onAirLoader)) onAirLoader.item.close(); else lazy(onAirLoader).open() }
    property alias dialogs: dialogsItem
    property alias addSheet: addSheetItem
    ChannelDialogs { id: dialogsItem; parent: shell; win: win; anchors.fill: parent; mixer: theMixer; live: win.engineLive; sources: win.sourceList; apps: win.appList; channels: win.channels }
    AddChannelSheet { id: addSheetItem; parent: shell; win: win }
    ChannelMenu { id: cardMenu; parent: shell; win: win }
    MeasureDialog {
        id: measure
        parent: shell
        mixer: theMixer
        effects: win.micChannel ? (win.micChannel.effects || []) : []
        onClosed: win.afterTune()
    }
    Loader { id: onAirLoader; active: false; sourceComponent: Component { OnAirPanel { parent: shell; win: self } } }
    FirstRun {
        id: firstRun
        parent: shell
        win: win
        onFinished: { win.lastCheckAt = Date.now(); win.lastCheckWords = "just now" }
    }
    Loader { id: shortcutsLoader; active: false; sourceComponent: Component { ShortcutsDialog { parent: shell } } }
    Loader { id: whatsNewLoader; active: false; sourceComponent: Component { WhatsNew { parent: shell; mixer: theMixer } } }
    TextDialog { id: textDialog; parent: shell }
    SluiceDialog {   // (0.16.0-beta.15) before Sluice restarts for an update while OBS is open
        id: restartDialog; parent: shell
        readonly property bool live: !!win.obs.streaming || !!win.obs.recording
        title: live ? (win.obs.streaming ? "OBS is streaming" : "OBS is recording") : "OBS is open"
        dialogWidth: 440
        Text {
            width: parent.width; wrapMode: Text.WordWrap
            text: win.obs.status === "connected" ? "It gets no sound from Sluice while Sluice restarts. Sluice connects it again by itself, which takes up to half a minute."
                                                 : "It loses Sluice's sound, and has it again only after you close OBS and open it."
            color: Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        }
        buttons: [
            HudButton { text: "Not now"; onClicked: restartDialog.close() },
            HudButton { text: "Restart Sluice"; checked: true; onClicked: { restartDialog.close(); mixer.restart() } }
        ]
    }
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
    Loader { id: appSetupLoader; active: false; sourceComponent: Component { AppSetupDialog { parent: shell; win: shell.theWin; mixer: theMixer; channels: win.channels; settings: win.settings } } }
    Loader { id: reportLoader; active: false; sourceComponent: Component { ReportDialog { parent: shell; mixer: theMixer } } }

    // updates: checked once a day at start (Settings › Updates), shown in the top bar
    property var update: ({})
    function readUpdate() { var t = mixer.update_state(); if (t) win.update = JSON.parse(t) }
    // (0.16.0-beta.12: and every day after that. It looked once, at the start, so a Sluice left on in the tray never heard of
    // an update. Not while one is being downloaded or waits to go in.)
    property bool lookedForUpdate: false
    Timer {
        interval: win.lookedForUpdate ? 24 * 3600 * 1000 : 15000; repeat: true
        running: !mixer.demo && mixer.snapshot === "" && !!win.settings.check_daily
        onTriggered: { win.lookedForUpdate = true; if (["checking", "downloading", "ready"].indexOf(win.update.state || "") < 0) mixer.check_daily(!!win.settings.auto_update) }
    }

    // the tray (optional: see Tray.qml), and what closing the window does (Settings › Startup and display)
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
                if (h.state === "crackle" || (win.engineLive.errors || []).length || win.fixes.length) return "warning"
                return ""
            })
            item.tooltip = Qt.binding(function() { return "Sluice: " + (win.micMuted ? "microphone muted" : "microphone live") + (win.fixes.length ? ". " + (win.fixes.length === 1 ? win.fixes[0].title : win.fixes.length + " things to fix") : "") })
            item.wanted.connect(function() { win.raiseWindow() })
            // (0.16.0-beta.12: a minimized window comes back; it was hidden, and took a second click)
            item.toggleWindow.connect(function() { if (win.looking()) win.hide(); else win.raiseWindow() })
            item.openOnAir.connect(function() { win.raiseWindow(); lazy(onAirLoader).open() })
            item.muteMe.connect(function() { win.setMicMuted(!win.micMuted) })
            item.quitSluice.connect(function() { win.quitting = true; Qt.quit() })
        }
    }
    // the live bar (0.16.0-beta.18, Settings › Streaming and calls): a small window above everything, a full-screen game too
    readonly property string barWhen: win.settings.live_bar || "never"
    readonly property bool barWanted: mixer.snapshot === "" && (barWhen === "always" || barWhen === "live" && airState !== "")
    readonly property bool onWayland: Qt.platform.pluginName.indexOf("wayland") === 0
    readonly property bool barFails: liveBar.status === Loader.Error
    Loader {
        id: liveBar
        active: win.barWanted
        source: "qrc:/qt/qml/Sluice/qml/" + (win.onWayland ? "LiveBar.qml" : "LiveBarPlain.qml")
        readonly property bool up: status === Loader.Ready
        onLoaded: {
            var at = win.settings.live_bar_at
            if (at) item.at = at
            item.transientParent = null         // (a window of its own: it is there while Sluice is in the tray, too)
            item.win = win.self
            item.placed.connect(function(x, y) { mixer.choose_setting("live_bar_at", JSON.stringify([x, y])) })
            // (a window that lies behind a game does not come forward by asking: made visible anew, it does)
            item.opened.connect(function() { if (win.visible && !win.active) win.hide(); win.raiseWindow() })
            item.visible = true
        }
    }
    Loader {   // (the drawing test's: the same bar, in this window)
        id: drawnBar
        parent: shell; active: false; z: 90
        anchors.horizontalCenter: shell.horizontalCenter; y: top.height + 10
        sourceComponent: LiveBarBody { win: shell.theWin; demo: shell.theWin.snapView.split("-")[1] || "" }
    }
    Timer {   // (the desktop closes it when its screen goes: made anew, it is on the one that is left)
        interval: 3000; repeat: true; running: liveBar.up
        onTriggered: if (!liveBar.item.visible) { liveBar.active = false; liveBar.active = Qt.binding(function() { return win.barWanted }) }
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
            var note = mixer.demo ? "" : mixer.start_note()
            if (note) { win.say(note); return }
            var seen = win.settings.notified_version || ""
            if (!mixer.demo && mixer.snapshot === "" && seen !== "" && seen !== mixer.version) {
                lazy(whatsNewLoader).show(mixer)
            } else if (!mixer.demo && seen === "") {
                mixer.edit("set_notified_version", JSON.stringify([mixer.version]))
            }
        }
    }
    Connections {
        target: mixer
        function onControl_asked(asked) {
            if (asked.indexOf("show") >= 0) win.raiseWindow()
            if (asked.indexOf("on-air") >= 0) {
                // (0.16.0-beta.12: with the window in the tray the panel opened inside it, where nobody could see it)
                if (win.looking()) win.toggleOnAir()
                else { win.raiseWindow(); win.lazy(onAirLoader).open() }
            }
        }
        function onQuit_asked() { Qt.quit() }
        function onUpdate_changed() { win.readUpdate() }
    }

    // the engine's levels, as often as the meters redraw while something shows them; four times a second in the tray
    property var engineLive: ({})
    Timer {
        interval: win.showingSound ? Theme.frameMs : liveBar.up ? 100 : 250
        repeat: true; running: !mixer.demo
        onTriggered: {
            var text = mixer.live()
            if (!text) return
            var l = JSON.parse(text)
            win.engineLive = l
            // (0.16.0-beta.12: switched by `sluice ctl hear-broadcast` too, which the window did not notice)
            if (l.hear_broadcast !== undefined && win.hearing !== l.hear_broadcast) win.hearing = l.hear_broadcast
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
                    lv[m] = Theme.meterPos(db)   // (0.16.0-beta.6: the sliders' own scale; faint noise is silence)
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
            layoutProblems().forEach(function(p) { console.warn("Sluice layout Error: " + p) })
            if (firstRun.visible && !firstRun.fits) console.warn("Sluice layout Error: first run's steps do not fit (" + win.width + "×" + win.height + ")")
        }
    }
    // (0.16.0-beta.13) buttons over each other, or outside their setting's row: Updates drew Skip, Download and Check now in a
    // pile when an update was waiting, and nothing looked. Two are only compared on the same sheet: a dialog may cover the
    // mixer.
    function layoutProblems() {
        var found = [], all = []
        function at(i) { var p = i.mapToItem(null, 0, 0), q = i.mapToItem(null, i.width, i.height); return { x: Math.min(p.x, q.x), y: Math.min(p.y, q.y), r: Math.max(p.x, q.x), b: Math.max(p.y, q.y) } }
        function named(b) { return "“" + (b.item.text || b.item.objectName || String(b.item).split("_")[0]) + "”" }
        function walk(i, sheet, row) {
            if (!i || !i.visible || i.opacity < 0.05) return
            if (i.contentY !== undefined || i.z >= 30 || i.isSheet) sheet = i
            if (i.isSetting && i.name !== undefined) row = i
            // (what is pressed: it has clicked() or toggled(), and takes the keys; not the mouse areas inside)
            var pressed = i.containsMouse === undefined && i.activeFocusOnTab && (typeof i.clicked === "function" || typeof i.toggled === "function")
            if (pressed && i.width > 2 && i.height > 2) {
                var b = { item: i, sheet: sheet, box: at(i) }
                if (row) { var r = at(row); if (b.box.y < r.y - 1 || b.box.b > r.b + 1 || b.box.x < r.x - 1 || b.box.r > r.r + 1) found.push(named(b) + " is outside its row, “" + row.name + "”") }
                all.push(b)
                return
            }
            for (var k = 0; k < i.children.length; k++) walk(i.children[k], sheet, row)
        }
        walk(shell.parent, null, null)
        for (var a = 0; a < all.length; a++)
            for (var c = a + 1; c < all.length; c++) {
                var p = all[a], q = all[c]
                if (p.sheet !== q.sheet) continue
                if (Math.min(p.box.r, q.box.r) - Math.max(p.box.x, q.box.x) > 1.5 && Math.min(p.box.b, q.box.b) - Math.max(p.box.y, q.box.y) > 1.5) found.push(named(p) + " and " + named(q) + " are over each other")
            }
        return found
    }
    function applySnapView() {
        if (win.snapView === "") return
        {
            var v = win.snapView, mic = win.micChannel
            if (/^settings\d*$/.test(v)) { win.tab = 1; settingsPage.section = parseInt(v.slice(8) || "1") - 1 }
            else if (v === "tune" && mic) { if (win.tuning !== mic.id) win.toggleTuning(mic) }
            else if (v === "effects") { var g = win.channels.find(function(c) { return c.id === "game" }) || win.channels[1]; if (win.tuning !== g.id) win.toggleTuning(g) }
            else if (v === "solo" && mic) { if (win.tuning !== mic.id) win.toggleTuning(mic); var e = (mic.effects || []).find(function(x) { return x.type === "noise_reducer" }) || (mic.effects || [])[0]; if (e) win.solo = e.id }
            else if (v === "channel") { win.selected = (win.channels.find(function(c) { return c.id === "game" }) || win.channels[1]).id; if (win.layout !== "full") win.panelOpen = true }
            else if (v === "output") { win.selected = "output"; if (win.layout !== "full") win.panelOpen = true }
            else if (v === "mic" && mic) { win.selected = mic.id; if (win.layout !== "full") win.panelOpen = true }
            else if (v === "large") mixer.choose_setting("text_size", "\"larger\"")
            else if (v === "search") search.open()
            else if (v === "many") { if (win.channels.length < 12) ["Podcast", "Guests", "Alerts", "Capture", "Extra"].forEach(function(n) { win.edit("add_channel", [n]) }) }
            else if (v === "onair") lazy(onAirLoader).open()
            // (0.16.0-beta.18) before you go live: all well, something to fix, and with OBS's sounds open
            else if (/^livebar/.test(v)) { if (v === "livebar-fix") { win.demoFix = "one"; win.lookForFixes() } drawnBar.active = true }
            else if (/^getready/.test(v)) {
                win.obs = { status: "connected", version: "33.0", streaming: false, recording: false }
                if (v === "getready-fix") { win.demoFix = "two"; win.lookForFixes() }
                var gr = lazy(onAirLoader); gr.demoReady = true; gr.open(); gr.more = v === "getready-more"
            }
            else if (v === "ready") win.obs = { status: "connected", version: "33.0", streaming: false, recording: false }
            else if (v === "notice") notice.show("Discord now uses your Sluice mic.\nIt gets your voice settings and your mutes", "Undo", "Discord", [], "", ["message-circle"])
            else if (v === "newapp") win.newApp("firefox", "Firefox")
            else if (v === "tuned") notice.show("Tuned your mic: gate, input level.", "Undo", "", [])
            else if (v === "inputs" && mic) dialogs.openInputs(mic)
            else if (v === "apps") dialogs.openApps(win.channels.find(function(c) { return c.id === "music" }) || win.channels[1])
            else if (v === "rename") dialogs.openRename(win.channels.find(function(c) { return c.id === "music" }) || win.channels[1])
            else if (v === "add") addSheetItem.start()
            else if (v === "menu") { cardMenu.asked = win.channels.find(function(c) { return c.id === "music" }) || win.channels[1]; cardMenu.x = Math.max(8, shell.width / 2 - 100); cardMenu.y = 90; cardMenu.open() }
            else if (v === "firstrun") firstRun.open()
            else if (v === "firstrun2") { firstRun.open(); firstRun.step = 1 }
            else if (v === "firstrun3") { firstRun.open(); firstRun.step = 2 }
            else if (v === "firstrun4") { firstRun.open(); firstRun.step = 3 }
            else if (v === "uninstall") lazy(uninstallLoader).start()
            else if (v === "appsetup") lazy(appSetupLoader).start()
            else if (v === "measure" && mic) measure.begin("room", mic)
            else if (v === "shortcuts") win.showShortcuts()
            else if (v === "whatsnew") { var wn = lazy(whatsNewLoader); wn.show(mixer) }
            else if (v === "report") { var r = lazy(reportLoader); r.extra = win.reportExtra(); r.start() }
            else if (v === "muted") win.demoMuted = true
            // (0.16.0-beta.13) what the demo never comes to by itself
            else if (v.indexOf("update-") === 0) {
                win.tab = 1; settingsPage.section = 3
                var st = v.slice(7)
                win.update = { state: st, version: "9.9.9", can_install: true, previous: "0.0.1", message: st === "error" ? "Could not reach GitHub: the connection timed out. Is the internet working? Try again in a moment." : "Sluice 9.9.9 is out." }
            }
            else if (v === "stopped") { win.demoStopped = true; win.engineLive = { running: false } }
            else if (v === "nomic") { win.edit("set_devices", ["mic", []]); win.selected = "mic"; if (win.layout !== "full") win.panelOpen = true }
            else if (v === "longnames") { win.edit("rename_channel", ["game", "A channel with a rather long name"]); win.selected = "game" }
            // (0.16.0-beta.15) OBS's own messages
            else if (v === "obsmic") { win.demoFix = "one"; win.lookForFixes(); win.watchObs({ obs_mic: true }) }
            else if (v === "obsrestart") { win.obs = { status: "connected", streaming: true }; restartDialog.open() }
            else if (v === "unheard") notice.show("OBS does not record Block Builder.\nIt plays on System, which has no source in OBS", "Put it on Game", "", [], "", ["radio", Theme.yellow])
            // (0.16.0-beta.16) what is to be fixed, and first run and On air with it
            // (0.16.0-beta.17)
            else if (v === "music") { win.selected = "music"; if (win.layout !== "full") win.panelOpen = true }
            else if (v === "removed") win.removeChannel(win.channelById("music"))
            else if (v === "bigtext") win.offerText()
            else if (v === "fix") { win.demoFix = "one"; win.lookForFixes() }
            else if (v === "fixes") { win.demoFix = "two"; win.lookForFixes(); win.openFixes() }
            else if (v === "settings-fix") { win.demoFix = "two"; win.lookForFixes(); win.tab = 1; settingsPage.section = 0 }
            else if (v === "firstrun-fix") { win.demoFix = "one"; win.lookForFixes(); firstRun.open(); firstRun.step = 3 }
            else if (v === "viewers") notice.show("You're talking, but your viewers can't hear you.\nYour mic is muted on stream", "Unmute on stream", "", [], "", ["mic-off", Theme.stream])
            else if (v.indexOf("obs-") === 0) { win.obs = { status: v.slice(4) }; var oa = lazy(onAirLoader); oa.demoObs = v.slice(4); oa.open() }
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
