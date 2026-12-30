// SPDX-License-Identifier: GPL-3.0-or-later
// What the live bar shows (0.16.0-beta.18): how long you have been live, your mic, and the Game and Music your viewers get. It grows
// when something is wrong, with the one button that puts it right: you talk while they can't hear you, no sound goes through, or
// one of the things to fix. LiveBar.qml and LiveBarPlain.qml are the small windows around it.
import QtQuick
import Sluice

Rectangle {
    id: root
    required property var win
    property string demo: ""                // (the drawing test's: "muted" or "fix")
    signal dragged(real dx, real dy)        // by how much, from where it is
    signal dropped()
    signal opened()

    // the two channels it shows: Game and Music, or the first ones that are neither the mic nor Desktop
    readonly property var shown: {
        var all = win.channels.filter(function(c) { return !(win.micChannel && c.id === win.micChannel.id) && !win.hasMic(c) && c.id !== "desktop" })
        var pick = ["gamepad-2", "music"].map(function(icon) { return all.find(function(c) { return win.iconOf(c) === icon }) }).filter(function(c) { return !!c })
        all.forEach(function(c) { if (pick.length < 2 && pick.indexOf(c) < 0) pick.push(c) })
        return pick.map(function(c) { return c.id })
    }
    readonly property bool off: win.micMuted || demo === "muted" || !!win.micChannel && win.isMuted(win.micChannel.id, "stream") || !!(win.mixById("stream") || {}).mute
    // what is wrong: {title, detail, button, act}
    readonly property var alert: {
        if (demo === "muted" || (win.toldMuted !== "" && stillTalking)) {
            var f = demo === "muted" ? "viewers" : win.mutedFor
            if (f === "") return null
            return { mic: true, title: f === "everyone" ? "Nobody can hear you" : win.airState === "recording" ? "The recording doesn't get you" : "Your viewers can't hear you",
                     detail: f === "everyone" ? "You're talking, but your mic is muted" : f === "stream" ? "Your whole stream is muted" : "Your mic is muted on stream",
                     button: f === "everyone" ? "Unmute" : f === "stream" ? "Unmute stream" : "Unmute on stream", act: f }
        }
        if (win.stoppedShown) return { title: "No sound goes through Sluice", detail: "It connects again by itself", button: "Open Sluice", act: "open" }
        var x = win.fixes[0]
        if (x && (demo === "fix" || fresh)) return { title: x.title, detail: win.fixes.length > 1 ? "And " + (win.fixes.length - 1) + " more to fix" : x.detail, button: x.button, act: "fix", fix: x }
        return null
    }
    // you talked while muted: for as long as you talk, and eight seconds more
    property bool stillTalking: false
    readonly property real voice: win.levels.__in === undefined ? -90 : win.levels.__in
    onVoiceChanged: if (win.toldMuted !== "" && voice > -30) { stillTalking = true; quiet.restart() }
    Timer { id: quiet; interval: 8000; onTriggered: root.stillTalking = false }
    // something new to fix: for twenty seconds, or while the mouse is on it. After that only the triangle stays.
    readonly property string wrong: win.fixes.map(function(f) { return f.id + (f.app || "") }).join(" ")
    property bool fresh: false
    onWrongChanged: { fresh = wrong !== ""; if (fresh) old.restart() }
    Component.onCompleted: { fresh = wrong !== ""; if (fresh) old.restart() }
    Timer { id: old; interval: 20000; onTriggered: if (over.containsMouse) restart(); else root.fresh = false }
    function doIt() {
        var a = alert
        if (!a) return
        if (a.act === "everyone") win.setMicMuted(false)
        else if (a.act === "stream") win.setMuted("output", "stream", false)
        else if (a.act === "viewers") win.setMuted(win.micChannel.id, "stream", false)
        else if (a.act === "fix") { if (["obsmic", "unheard"].indexOf(a.fix.id) < 0 || a.fix.id === "unheard" && !a.fix.to) opened(); win.fix(a.fix) }
        else opened()
    }

    readonly property color warm: alert && !alert.mic && alert.act === "fix" ? Theme.yellow : Theme.stream
    width: Math.ceil((alert ? said.width : meters.width) + 28)
    height: alert ? Math.max(said.height + 18, Theme.px(52)) : Theme.px(34)
    radius: 10
    color: Theme.bg
    border.color: alert ? warm : "#33ffffff"
    border.width: alert ? 1.5 : 1
    Accessible.role: alert ? Accessible.AlertMessage : Accessible.Grouping
    Accessible.name: alert ? alert.title + ". " + alert.detail : "Live bar"

    MouseArea {   // drag it anywhere; a click opens Sluice
        id: over
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: moved ? Qt.ClosedHandCursor : Qt.OpenHandCursor
        property real fromX: 0
        property real fromY: 0
        property bool moved: false
        onPressed: function(m) { fromX = m.x; fromY = m.y; moved = false }
        onPositionChanged: function(m) {
            if (!pressed) return
            if (!moved && Math.abs(m.x - fromX) + Math.abs(m.y - fromY) < 6) return
            moved = true
            root.dragged(m.x - fromX, m.y - fromY)
        }
        onReleased: { if (moved) root.dropped(); else root.opened(); moved = false }
        onCanceled: { if (moved) root.dropped(); moved = false }
    }

    component Meter: Rectangle {
        property real value: 0
        property color ink: Theme.text
        width: Theme.px(40); height: 5; radius: 2.5; color: "#2a2b2f"
        anchors.verticalCenter: parent ? parent.verticalCenter : undefined
        Rectangle { width: Math.max(0, Math.min(1, parent.value)) * parent.width; height: parent.height; radius: 2.5; color: parent.ink }
    }
    Row {
        id: meters
        visible: !root.alert
        x: 14; height: parent.height; spacing: 14
        Row {
            spacing: 7; height: parent.height
            Rectangle { width: 7; height: 7; radius: 3.5; anchors.verticalCenter: parent.verticalCenter; color: root.win.airState !== "" ? Theme.stream : Theme.faint }
            Words { id: time; anchors.verticalCenter: parent.verticalCenter; text: root.win.liveFor || "Not live"; weight: 1; size: 13; color: root.win.airState !== "" ? Theme.text : Theme.dim
                // (as wide as its digits are at their widest, so that the bar does not twitch every second)
                width: root.win.liveFor ? Math.ceil(widest.width) : implicitWidth
                TextMetrics { id: widest; font: time.font; text: root.win.liveFor.replace(/[0-9]/g, "0") } }
        }
        Row {
            visible: root.win.micChannel !== null
            spacing: 7; height: parent.height
            Icon { name: root.off ? "mic-off" : "mic"; size: 15; anchors.verticalCenter: parent.verticalCenter; color: root.off ? Theme.stream : root.win.talkingNow || root.win.mixer.demo ? Theme.green : Theme.text2 }
            Meter { ink: root.off ? Theme.faint : Theme.green; value: root.win.micChannel ? (root.off ? Theme.meterPos(root.voice) : root.win.liveOf(root.win.micChannel.id, "stream")) : 0 }
        }
        Repeater {
            model: root.shown
            Row {
                id: one
                required property string modelData
                readonly property bool gone: root.win.isMuted(modelData, "stream") || root.win.isMuted("output", "stream")
                spacing: 7; height: meters.height
                Icon { name: root.win.iconOf(root.win.channelById(one.modelData)); size: 15; anchors.verticalCenter: parent.verticalCenter; color: one.gone ? Theme.faint : Theme.text }
                Meter { value: one.gone ? 0 : root.win.liveOf(one.modelData, "stream") }
            }
        }
        Icon { visible: root.win.fixes.length > 0; name: "triangle-alert"; size: 15; anchors.verticalCenter: parent.verticalCenter; color: Theme.yellow
            MouseArea { anchors.fill: parent; anchors.margins: -9; cursorShape: Qt.PointingHandCursor; onClicked: { root.fresh = true; old.restart() } } }
    }
    Row {
        id: said
        visible: !!root.alert
        x: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 12
        Icon { name: root.alert && root.alert.mic ? "mic-off" : "triangle-alert"; size: 18; anchors.verticalCenter: parent.verticalCenter; color: root.warm }
        Column {
            anchors.verticalCenter: parent.verticalCenter
            Words { text: root.alert ? root.alert.title : ""; weight: 1; size: 13.5; width: Math.min(implicitWidth, 340); elide: Text.ElideRight }
            Words { text: root.alert ? root.alert.detail : ""; size: 12; color: Theme.dim; width: Math.min(implicitWidth, 340); elide: Text.ElideRight }
        }
        HudButton { anchors.verticalCenter: parent.verticalCenter; text: root.alert ? root.alert.button : ""; checked: true; tone: root.alert && root.alert.mic ? Theme.stream : Theme.text; onClicked: root.doIt() }
    }
}
