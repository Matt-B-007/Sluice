// SPDX-License-Identifier: GPL-3.0-or-later
// On air (0.16.0-beta.10: opens under its button, top right): what your stream gets right now, the mutes that matter while live,
// Hear my stream, and every sound source in OBS with its level, its fader and whether you hear it.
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
    function open() { visible = true; forceActiveFocus() }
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
    property var obs: ({})
    // OBS's state, five times a second while the panel is open (its sources' levels move). The rows are made from the
    // sources' names, which change only when a source is added, removed or renamed: made from the state itself, a fader
    // being dragged would be made again under the mouse (0.15.0-beta.21).
    Timer {
        interval: 200; repeat: true; running: root.visible; triggeredOnStart: true
        onTriggered: {
            // (the demo has a pretend OBS, so the drawing test draws these rows)
            var t = root.mixer.demo && root.demoObs !== "" ? JSON.stringify({ status: root.demoObs, detail: "OBS is not open (Sluice connects when it opens)" }) : root.mixer.demo ? JSON.stringify({ status: "connected", version: "33.0", streaming: true, recording: false, sources: [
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
                    Words { x: 19; text: "On air"; size: 16; weight: 2; Accessible.role: Accessible.Heading }
                    Words { anchors.right: closeButton.left; anchors.rightMargin: 6; y: 2; width: Math.min(implicitWidth, parent.width - 130); elide: Text.ElideRight; color: Theme.dim
                        text: root.up ? "OBS " + (root.obs.version || "") + (root.obs.streaming ? ", streaming" : "") + (root.obs.recording ? ", recording" : "") + (!root.obs.streaming && !root.obs.recording ? ", off air" : "") : "OBS not connected" }
                    HudButton { id: closeButton; anchors.right: parent.right; anchors.rightMargin: -8; y: -3; flat: true; icon: "x"; width: 28; height: 28; onClicked: root.close(); Accessible.name: "Close" }
                }
                Rectangle {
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
                    }
                }
                // (0.16.0-beta.13) OBS not connected: why, and what to do about it
                Item { visible: !root.up; width: 1; height: 14 }
                Rectangle {
                    visible: !root.up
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
                Words { visible: root.up; topPadding: 18; bottomPadding: 6; text: root.obsNames.length ? "Sound in OBS" : "OBS has no sound sources"; size: 12; weight: 1; color: Theme.dim }
                // each sound source in OBS: the fader is its level on your stream; "I hear it" is OBS's Monitor and Output
                Repeater {
                    model: root.up ? root.obsNames : []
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
                Words { visible: root.up && root.obsNames.length > 0; topPadding: 6; width: parent.width; wrapMode: Text.WordWrap; text: "Leave Sluice's own sources at 0 dB and mix here."; size: 12; color: Theme.dim }
            }
        }
    }
}
