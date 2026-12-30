// SPDX-License-Identifier: GPL-3.0-or-later
// On air (0.16.0-beta.10: opens under its button, top right): what your stream gets right now, the mutes that matter while live,
// Hear my stream, and every sound source in OBS with its level, its fader and whether you hear it. Before you are live it is Get ready
// (0.16.0-beta.18): what Sluice has seen for itself, what is wrong first with its button, and five seconds of what your viewers would
// hear; the rest is one click away.
import QtQuick
import QtQuick.Controls
import Sluice

FocusScope {
    id: root
    property var win: null
    readonly property var mixer: win.mixer
    anchors.fill: parent
    visible: false
    onVisibleChanged: if (visible) Theme.opened(root); else Theme.closed(root)
    z: 90
    function open() { more = false; look(); visible = true; forceActiveFocus() }
    function close() { visible = false; Theme.focusBack(parent) }
    Keys.onEscapePressed: close()
    readonly property var stream: { win.settings; return win.mixById("stream") }
    readonly property bool micMuted: win.micMuted
    // (0.16.0-beta.8) muted for your audience only: the panel said your microphone was live
    readonly property var mic: win.micChannel
    readonly property bool micOffStream: !!(mic && mic.mutes && mic.mutes.stream) || !!stream.mute
    // (0.16.0-beta.16) "live on stream" was said with OBS closed too, and whatever OBS recorded
    readonly property var gets: win.obsGets
    readonly property bool wrongMic: gets.mic === false && !micMuted
    // --- Get ready
    readonly property bool live: win.airState !== ""
    property bool more: false               // (OBS's sounds and the mutes, before you are live)
    property var checks: []                 // [{state: "bad" | "wait" | "ok", title, detail, button, fix}]
    readonly property int bad: checks.filter(function(c) { return c.state === "bad" }).length
    readonly property int waiting: checks.filter(function(c) { return c.state === "wait" }).length
    function look() { var c = readyChecks(); if (JSON.stringify(c) !== JSON.stringify(checks)) checks = c }
    Timer { interval: 500; repeat: true; running: root.visible; onTriggered: root.look() }
    function readyChecks() {
        var out = [], g = win.obsGets, up = win.obs.status === "connected", now = Date.now()
        var had = function(id) { return win.fixes.some(function(f) { return f.id === id }) }
        if (!win.soundRuns) out.push({ state: "bad", title: "No sound goes through Sluice", detail: "It tries again by itself", button: "Check my setup", fix: { act: "check" } })
        win.fixes.forEach(function(f) { out.push({ state: "bad", title: f.title, detail: f.detail, button: f.button, fix: f }) })
        // your microphone: muted, or heard by Sluice just now, and how loud
        var off = !!(mic && mic.mutes && mic.mutes.stream), heard = win.micHeardAt ? now - win.micHeardAt : -1
        if (!win.mixer.demo && had("nomic") || had("silent")) {}
        else if (!mic) out.push({ state: "wait", title: "Your mic", detail: "None is chosen, so your viewers will not hear you", button: "Choose", fix: { id: "nomic" } })
        else if (micMuted) out.push({ state: "wait", title: "Your mic is muted", detail: "Everywhere", button: "Unmute", fix: { act: "unmute" } })
        else if (stream.mute) out.push({ state: "wait", title: "Your stream is muted", detail: "Your viewers will hear nothing", button: "Unmute", fix: { act: "unmute-stream" } })
        else if (off) out.push({ state: "wait", title: "Your mic is muted on stream", detail: "Your viewers will not hear you", button: "Unmute", fix: { act: "unmute-mic" } })
        else if (win.mixer.demo || heard >= 0 && heard < 600000) out.push({ state: "ok", title: "Your mic", detail: "Heard you " + (heard < 60000 ? "just now" : win.agoWords(win.micHeardAt)) + (win.mixer.demo ? ", at a good level" : win.micLoud > -3 ? ", very loud" : win.micLoud < -30 ? ", but quietly" : ", at a good level") })
        else out.push({ state: "wait", title: "Your mic", detail: "Say something: Sluice has not heard you yet" })
        // OBS: what it records at this moment
        if (!up) { if (!had("password")) out.push({ state: "wait", title: win.obs.status === "disabled" ? "OBS does not let Sluice in yet" : win.obs.status === "no-obs" ? "OBS was not found" : "OBS is not open", detail: win.obs.status === "disabled" || win.obs.status === "no-obs" ? "Sluice cannot see what it records" : "Sluice connects by itself when it opens", button: win.obs.status === "disabled" ? "Set up OBS" : "", fix: { act: "obs" } }) }
        else if (!had("obsmic") && !had("twice")) {
            var sound = g.all ? "everything you play" : g.some ? "the channels it has a source for" : ""
            if (g.mic === true && sound) out.push({ state: "ok", title: "OBS", detail: "Gets your mic once, and " + sound })
            else out.push({ state: "wait", title: "OBS", detail: g.mic === true ? "Gets your mic, but nothing you play yet" : sound ? "Gets " + sound + ", but has no source for your mic" : "Records nothing from Sluice yet", button: "Set up OBS", fix: { act: "obs" } })
        }
        // voice chats: only what is heard in a call right now
        ;(win.mixer.demo ? [{ checks: [{ ok: true, text: "Discord hears Sluice: Mic" }] }] : win.setup.cards || []).forEach(function(c) {
            if (c.key !== undefined && c.key !== "discord" && c.key !== "calls") return
            var hears = (c.checks || []).find(function(x) { return x.ok === true && / hears Sluice: /.test(x.text || "") })
            if (hears) out.push(mic && mic.mutes && mic.mutes.chat ? { state: "wait", title: "Voice chat", detail: "You are muted there" } : { state: "ok", title: "Voice chat", detail: hears.text.replace(/ hears .*/, "") + " hears your Sluice mic" })
        })
        var where = win.headphones
        out.push(where.there ? { state: "ok", title: "Headphones", detail: where.name } : { state: "bad", title: "Your headphones are not connected", detail: where.name, button: "Choose", fix: { act: "output" } })
        var order = { bad: 0, wait: 1, ok: 2 }
        return out.map(function(c, i) { return [c, i] }).sort(function(a, b) { return order[a[0].state] - order[b[0].state] || a[1] - b[1] }).map(function(x) { return x[0] })
    }
    function doFix(f) {
        if (f.act === "unmute") win.setMicMuted(false)
        else if (f.act === "unmute-stream") win.setMuted("output", "stream", false)
        else if (f.act === "unmute-mic") win.setMuted(mic.id, "stream", false)
        else if (f.act === "output") { close(); win.tab = 0; win.choose("output"); if (win.layout !== "full") win.panelOpen = true }
        else if (f.act) { close(); win.act(f.act) }
        else { if (f.id !== "unheard" && f.id !== "obsmic") close(); win.fix(f) }
        look()
    }
    property bool demoReady: false          // (the drawing test's: OBS open, not live)
    property var obs: ({})
    // OBS's state, five times a second while the panel is open (its sources' levels move). The rows are made from the
    // sources' names, which change only when a source is added, removed or renamed: made from the state itself, a fader
    // being dragged would be made again under the mouse (0.15.0-beta.21).
    Timer {
        interval: 200; repeat: true; running: root.visible; triggeredOnStart: true
        onTriggered: {
            // (the demo has a pretend OBS, so the drawing test draws these rows)
            var t = root.mixer.demo && root.demoObs !== "" ? JSON.stringify({ status: root.demoObs, detail: "OBS is not open (Sluice connects when it opens)" }) : root.mixer.demo ? JSON.stringify({ status: "connected", version: "33.0", streaming: !root.demoReady, recording: false, sources: [
                { name: "Game", kind: "pulse_output_capture", device: "sluice_solo_game_mic", muted: false, volume_db: 0, level_db: -14, hear: false },
                { name: "Sluice Mic", kind: "pulse_input_capture", device: "sluice_obs_mic", muted: false, volume_db: 0, level_db: -20, hear: false },
                { name: "Browser source with a long name from the overlay", kind: "browser_source", device: "", muted: false, volume_db: -6.5, level_db: -32, hear: true },
                { name: "Intro video", kind: "ffmpeg_source", device: "", muted: true, volume_db: -12, level_db: -90, hear: false }] })
                : (root.mixer.obs_state() || "{}")
            if (t === root.obsText) return
            root.obsText = t
            root.obs = JSON.parse(t)
            var names = (root.obs.sources || []).map(function(x) { return x.name })
            if (names.join("\n") !== root.obsNames.join("\n")) root.obsNames = names
        }
    }
    property string obsText: ""
    property string demoObs: ""             // (the drawing test's: OBS away, or its password wrong)
    property var obsNames: []
    readonly property bool up: obs.status === "connected"
    function source(name) { return (obs.sources || []).find(function(x) { return x.name === name }) || ({ name: name, device: "", level_db: -90, volume_db: 0 }) }
    function kindWords(kind) { return /browser/.test(kind) ? "Browser source" : /ffmpeg|vlc|media/.test(kind) ? "Media source" : /capture/.test(kind) ? "Audio capture" : "" }
    // (0.16.0-beta.8: any of Sluice's devices, or OBS's own Desktop Audio and Mic/Aux on Default, which is Sluice: with a
    // source per channel, or as a fresh OBS comes, it said that no source records the stream)
    readonly property bool obsRecords: (obs.sources || []).some(function(x) { return /^(sluice_|default$)/.test(x.device || "") && !x.muted })
    component Line: Item {
        id: line
        property string text: ""
        property string sub: ""
        property bool first: false
        default property alias control: holder.data
        width: parent ? parent.width : 380; height: Math.max(Theme.px(48), col.height + 16)
        Rectangle { visible: !line.first; width: parent.width; height: 1; color: Theme.line }
        Column { id: col; anchors.verticalCenter: parent.verticalCenter; width: parent.width - holder.width - 14
            Words { width: parent.width; wrapMode: Text.WordWrap; text: line.text }
            Words { visible: line.sub !== ""; width: parent.width; wrapMode: Text.WordWrap; text: line.sub; size: 12; color: Theme.dim } }
        Item { id: holder; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: childrenRect.width; height: childrenRect.height }
    }
    Rectangle { anchors.fill: parent; color: "#7008090a"; MouseArea { anchors.fill: parent; onClicked: root.close() } }
    Rectangle {
        id: sheet
        x: parent.width - width - 14; y: 58
        width: Math.min(430, root.width - 28)
        height: Math.min(body.height + 36, root.height - y - 12)
        radius: 14; color: Theme.sheet; border.color: Theme.edge
        MouseArea { anchors.fill: parent; onWheel: function(w) { w.accepted = true } }
        Flickable {
            id: scroller
            anchors.fill: parent; anchors.topMargin: 18; anchors.bottomMargin: 8; clip: true
            contentHeight: body.height + 10
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: scroller.contentHeight > scroller.height + 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff; width: 7 }
            Column {
                id: body
                x: 20; width: sheet.width - 40
                Item {
                    width: parent.width; height: 34
                    Rectangle { y: 7; width: 9; height: 9; radius: 5; color: root.win.airState !== "" ? Theme.stream : "transparent"; border.color: root.win.airState !== "" ? "transparent" : Theme.dim }
                    Words { x: 19; text: root.live ? "On air" : "Get ready"; size: 16; weight: 2; Accessible.role: Accessible.Heading }
                    Words { anchors.right: closeButton.left; anchors.rightMargin: 6; y: 2; width: Math.min(implicitWidth, parent.width - 130); elide: Text.ElideRight; color: Theme.dim
                        text: root.up ? "OBS " + (root.obs.version || "") + (root.obs.streaming ? ", streaming" : "") + (root.obs.recording ? ", recording" : "") + (!root.obs.streaming && !root.obs.recording ? ", not live yet" : "") : "OBS not connected" }
                    HudButton { id: closeButton; anchors.right: parent.right; anchors.rightMargin: -8; y: -3; flat: true; icon: "x"; width: 28; height: 28; onClicked: root.close(); Accessible.name: "Close" }
                }
                Words {
                    visible: !root.live
                    width: parent.width; wrapMode: Text.WordWrap; topPadding: 2; bottomPadding: 12; size: 18; weight: 2
                    text: root.bad ? root.bad + (root.bad === 1 ? " thing" : " things") + " to fix before you go live" : root.waiting ? "Almost ready" : "You're ready to go live"
                }
                Rectangle {   // (while live: only what is wrong)
                    id: checkBox
                    readonly property var shown: root.live ? root.checks.filter(function(c) { return c.state === "bad" }) : root.checks
                    visible: shown.length > 0
                    width: parent.width; height: checkRows.height; radius: 11; color: Theme.group; border.color: "#12ffffff"; clip: true
                    Column {
                        id: checkRows
                        width: parent.width
                        Repeater {
                            model: checkBox.shown
                            Item {
                                id: check
                                required property var modelData
                                required property int index
                                readonly property string look: modelData.state
                                readonly property bool under: checkFix.visible && width - checkWords.x - checkFix.width - 24 < Theme.px(125)     // (no room beside: the button below)
                                width: checkRows.width; height: Math.max(Theme.px(50), checkWords.height + 18 + (under ? checkFix.height + 9 : 0))
                                Rectangle { visible: check.look === "bad"; anchors.fill: parent; anchors.margins: 1; radius: 10; color: "#14ffc94d" }
                                Rectangle { visible: check.index > 0; x: 16; width: parent.width - 32; height: 1; color: Theme.line }
                                Icon { x: 15; anchors.verticalCenter: parent.verticalCenter; name: check.look === "bad" ? "triangle-alert" : check.look === "wait" ? "circle" : "circle-check"; size: 17; color: check.look === "bad" ? Theme.yellow : check.look === "wait" ? Theme.dim : Theme.green }
                                Column {
                                    id: checkWords
                                    x: 27 + Theme.px(18); y: check.under ? 9 : (parent.height - height) / 2
                                    width: parent.width - x - 14 - (checkFix.visible && !check.under ? checkFix.width + 10 : 0)
                                    Words { width: parent.width; wrapMode: Text.WordWrap; text: check.modelData.title }
                                    Words { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; text: check.modelData.detail || ""; size: 12; color: Theme.dim }
                                }
                                HudButton { id: checkFix; visible: text !== ""; x: check.under ? checkWords.x : parent.width - width - 13; y: check.under ? parent.height - height - 9 : (parent.height - height) / 2; height: Theme.px(28); text: check.modelData.button || ""; checked: check.look === "bad"; onClicked: root.doFix(check.modelData.fix); Accessible.name: text + ": " + check.modelData.title }
                            }
                        }
                    }
                }
                Item { visible: checkBox.visible; width: 1; height: 14 }
                HudButton {
                    visible: !root.live
                    width: parent.width; height: Theme.px(34)
                    icon: root.win.hearStream && root.win.hearState !== "idle" ? "" : "play"
                    text: !root.win.hearStream || root.win.hearState === "idle" ? "Play what my viewers would hear" : root.win.hearState === "recording" ? "Recording 5 seconds… Stop" : "Playing it back… Stop"
                    enabled: root.win.hearState === "idle" || root.win.hearStream
                    onClicked: root.win.playStream()
                    Accessible.description: "Records five seconds of your stream, then plays them in your headphones only"
                }
                Words { visible: !root.live; width: parent.width; wrapMode: Text.WordWrap; horizontalAlignment: Text.AlignHCenter; topPadding: 7; bottomPadding: 14; size: 12; color: Theme.dim; text: "Five seconds, to you alone, then deleted. Without what OBS itself adds or mutes." }
                PanelLine {   // the rest, one click away
                    visible: !root.live
                    icon: root.more ? "chevron-up" : "chevron-down"
                    text: "Sound in OBS, and my mutes"
                    tail: root.up ? root.obsNames.length + (root.obsNames.length === 1 ? " source" : " sources") : ""
                    onClicked: root.more = !root.more
                }
                Item { visible: root.more && !root.live; width: 1; height: 8 }
                Rectangle {
                    visible: root.live || root.more
                    width: parent.width; height: top.height; radius: 11; color: Theme.group; border.color: "#12ffffff"
                    Column {
                        id: top
                        x: 16; width: parent.width - 32
                        Line {
                            first: true
                            text: root.micMuted ? "Your mic is muted everywhere" : root.micOffStream ? "Your mic is muted on stream" : root.wrongMic ? "OBS has the wrong copy of your mic"
                                : root.win.airState === "streaming" ? "Your mic is live on stream" : root.win.airState === "recording" ? "Your mic is being recorded" : root.up ? "Your mic is ready" : "Your mic is ready for OBS"
                            sub: !root.micMuted && root.micOffStream ? (root.mic && root.mic.mutes && root.mic.mutes.chat ? "Voice chats do not hear you either" : "Voice chats still hear you") : root.wrongMic ? "Muting it on stream does not mute you there" : root.up && root.gets.mic === null ? "But OBS has no source for it" : ""
                            HudButton {
                                height: Theme.px(28)
                                readonly property bool off: root.micMuted || !!(root.mic && root.mic.mutes && root.mic.mutes.stream)
                                text: off ? "Unmute" : "Mute on stream"; checked: off; tone: off ? Theme.stream : Theme.text
                                enabled: !!root.mic
                                onClicked: { if (root.micMuted) root.win.setMicMuted(false); else root.win.setMuted(root.mic.id, "stream", !off) }
                                Accessible.name: off ? "Unmute my mic" : "Mute my mic on the stream"
                            }
                        }
                        Line {
                            text: root.stream.mute ? "Your stream is muted" : root.up ? (root.win.airState !== "" ? "Your stream is on" : "Your stream is ready") : "Your stream is ready for OBS"
                            sub: root.stream.mute ? "Your viewers hear nothing from Sluice" : !root.up ? "It starts as soon as OBS records it" : root.obsRecords ? "OBS gets it" : "But nothing in OBS records from Sluice"
                            HudButton { height: Theme.px(28); text: root.stream.mute ? "Unmute" : "Mute stream"; checked: !!root.stream.mute; tone: root.stream.mute ? Theme.stream : Theme.text; onClicked: root.win.setMuted("output", "stream", !root.stream.mute) }
                        }
                        Line {
                            text: "Hear my stream"; sub: "What your viewers get, in your headphones"
                            SluiceSwitch { checked: root.win.hearing; onToggled: { root.win.toggleHear(); checked = Qt.binding(function() { return root.win.hearing }) } Accessible.name: "Hear my stream" }
                        }
                        Line {
                            visible: root.live
                            text: "Play back 5 seconds of it"; sub: "To you alone, then it is deleted"
                            HudButton { height: Theme.px(28); enabled: root.win.hearState === "idle" || root.win.hearStream; text: !root.win.hearStream || root.win.hearState === "idle" ? "Play" : root.win.hearState === "recording" ? "Recording…" : "Stop"; onClicked: root.win.playStream(); Accessible.name: "Play back 5 seconds of my stream" }
                        }
                    }
                }
                // (0.16.0-beta.13) OBS not connected: why, and what to do about it
                Item { visible: !root.up && (root.live || root.more); width: 1; height: 14 }
                Rectangle {
                    visible: !root.up && (root.live || root.more)
                    width: parent.width; height: away.height + 4; radius: 11; color: Theme.group; border.color: "#12ffffff"
                    Line {
                        id: away
                        first: true; x: 16; width: parent.width - 32
                        readonly property bool closed: ["not-running", "", undefined].indexOf(root.obs.status) >= 0
                        text: closed ? "OBS is not open" : root.obs.status === "wrong-password" ? "OBS needs its password" : root.obs.status === "no-obs" ? "OBS was not found" : root.obs.status === "disabled" ? "OBS does not let Sluice in yet" : "OBS is not connected"
                        sub: closed ? "Sluice connects by itself when it opens" : root.obs.status === "wrong-password" ? "OBS did not take the password in its own settings" : root.obs.detail || ""
                        HudButton { visible: !away.closed; height: Theme.px(28); text: "Set up OBS"; onClicked: { root.close(); root.win.act("obs") } }
                    }
                }
                Words { visible: root.up && (root.live || root.more); topPadding: 18; bottomPadding: 6; text: root.obsNames.length ? "Sound in OBS" : "OBS has no sound sources"; size: 12; weight: 1; color: Theme.dim }
                // each sound source in OBS: the fader is its level on your stream; "I hear it" is OBS's Monitor and Output
                Repeater {
                    model: root.up && (root.live || root.more) ? root.obsNames : []
                    Item {
                        id: src
                        required property string modelData
                        readonly property var s: root.source(modelData)
                        readonly property bool ours: (s.device || "").indexOf("sluice_") === 0
                        width: body.width; height: 78
                        Rectangle { width: parent.width; height: 1; color: Theme.line }
                        Row {
                            y: 15; spacing: 10; width: parent.width - mute.width - 10
                            Words { id: srcName; text: src.modelData; width: Math.min(implicitWidth, parent.width - from.implicitWidth - 10); elide: Text.ElideRight }
                            Words { id: from; anchors.baseline: srcName.baseline; text: src.ours ? "from Sluice" : root.kindWords(src.s.kind || ""); size: 12; color: Theme.dim }
                        }
                        HudButton { id: mute; anchors.right: parent.right; y: 11; width: Theme.px(76); height: Theme.px(26); text: src.s.muted ? "Muted" : "Mute"; checked: !!src.s.muted; tone: src.s.muted ? Theme.stream : Theme.text; onClicked: root.mixer.obs_set_mute(src.modelData, !src.s.muted); Accessible.name: src.modelData + " in OBS: " + (src.s.muted ? "unmute" : "mute") }
                        Item {
                            id: line2
                            y: 44; width: parent.width; height: 24
                            readonly property real w: width - 60 - (hear.visible ? hear.width + 12 : 0)
                            MeterFall { id: fall; live: Math.max(0, Math.min(1, ((src.s.level_db || -90) + 60) / 66)); muted: !!src.s.muted }
                            Rectangle { y: 9; width: line2.w; height: 6; radius: 3; color: Theme.well; border.color: "#1cffffff"
                                Rectangle { width: parent.width * slider.frac(slider.shown); height: 6; radius: 3; color: Theme.stream; opacity: 0.2 }
                                Rectangle { width: parent.width * fall.shown; height: 6; radius: 3; color: Theme.stream } }
                            PlainSlider {
                                id: slider
                                width: line2.w; height: 24; from: -60; to: 6; stepSize: 0.5; bare: true
                                value: Math.max(-60, src.s.volume_db || 0)
                                onMoved: function(v) { root.mixer.obs_set_volume(src.modelData, v <= -60 ? -100 : v) }
                                Accessible.name: src.modelData + " in OBS"
                                Accessible.description: level.text
                            }
                            Words { id: level; x: line2.w + 4; width: 56; horizontalAlignment: Text.AlignRight; anchors.verticalCenter: parent.verticalCenter; size: 12; color: Theme.dim; text: slider.shown <= -60 ? "−∞ dB" : (slider.shown > 0 ? "+" : "") + slider.shown.toFixed(1).replace("-", "−") + " dB" }
                            Row {
                                id: hear
                                visible: !src.ours
                                anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 8
                                Words { anchors.verticalCenter: parent.verticalCenter; text: "I hear it"; size: 12 }
                                SluiceSwitch { checked: !!src.s.hear; onToggled: root.mixer.obs_set_hear(src.modelData, checked); Accessible.name: "I hear " + src.modelData }
                            }
                        }
                    }
                }
                Words { visible: root.up && (root.live || root.more) && root.obsNames.length > 0; topPadding: 6; width: parent.width; wrapMode: Text.WordWrap; text: "Leave Sluice's own sources at 0 dB and mix here."; size: 12; color: Theme.dim }
            }
        }
    }
}
