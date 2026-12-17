// SPDX-License-Identifier: GPL-3.0-or-later
// The strip (0.16.0-beta.1): a narrow window (under 760 pixels) as one row for each channel: a small circle with both
// rings, the name, You and Stream as numbers, Link and M (mute it in both). Drag a row sideways to set its level.
import QtQuick
import QtQuick.Controls
import Sluice

Flickable {
    id: root
    property var win: null
    contentHeight: list.height
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
    readonly property var rows: {
        var out = []
        var mic = win.micChannel
        if (mic) out.push({ kind: "mic", id: mic.id })
        win.channelIds.forEach(function(id) { if (!mic || id !== mic.id) out.push({ kind: "channel", id: id }) })
        out.push({ kind: "mix", id: "monitor" }); out.push({ kind: "mix", id: "stream" })
        return out
    }
    Column {
        id: list
        width: root.width
        Repeater {
            model: root.rows
            Item {
                id: row
                required property var modelData
                readonly property bool isMix: modelData.kind === "mix"
                readonly property bool isMic: modelData.kind === "mic"
                readonly property var ch: isMix ? null : root.win.channelById(modelData.id)
                readonly property var mix: isMix ? root.win.mixById(modelData.id) : null
                readonly property real youDb: isMix ? (mix.gain_db || 0) : (ch.levels && ch.levels.monitor !== undefined ? ch.levels.monitor : 0)
                readonly property real streamDb: isMix ? 0 : (ch.levels && ch.levels.stream !== undefined ? ch.levels.stream : 0)
                readonly property bool youMuted: isMix ? !!mix.mute : (isMic && root.win.micMuted) || !!(ch.mutes && ch.mutes.monitor)
                readonly property bool streamMuted: isMix ? false : (isMic && root.win.micMuted) || !!(ch.mutes && ch.mutes.stream)
                readonly property var lv: isMix ? ({}) : (root.win.levels[modelData.id] || ({}))
                width: list.width; height: 56
                LevelDial {
                    x: 10; anchors.verticalCenter: parent.verticalCenter
                    width: 46; height: 46
                    pair: !row.isMix
                    blocks: 12; thickness: row.isMix ? 7 : 4.5; ringGap: 2.5
                    showEnds: false; showDb: false; centreText: " "
                    mutedWord: false
                    youColor: row.isMix && row.modelData.id === "stream" ? Theme.stream : Theme.you
                    youDb: row.youDb; streamDb: row.streamDb
                    youMuted: row.youMuted; streamMuted: row.streamMuted
                    youMuteColor: row.isMic && !root.win.micMuted ? Theme.faint : Theme.red
                    youLive: row.isMix ? root.win.mixLive(row.modelData.id) : (row.lv.monitor || 0)
                    streamLive: row.lv.stream || 0
                    linked: !!(row.ch && row.ch.linked)
                    mixer: root.win.mixer
                    caption: row.isMix ? Theme.mixName(row.modelData.id) : row.ch.label
                    onMoved: function(which, db) {
                        if (row.isMix) root.win.edit("set_master", [row.modelData.id, db])
                        else root.win.mixer.set_level(row.modelData.id, which, db)
                    }
                }
                Column {
                    x: 66; anchors.verticalCenter: parent.verticalCenter
                    Text {
                        text: (row.isMix ? Theme.mixName(row.modelData.id) : row.isMic ? "Mic" : row.ch.label).toUpperCase()
                        color: row.isMix && row.modelData.id === "stream" ? Theme.stream : Theme.you
                        font.family: Theme.textFamily; font.pixelSize: Theme.px(10); font.letterSpacing: 2.4
                    }
                    Text {
                        textFormat: Text.StyledText
                        text: (row.youMuted && (!row.isMic || root.win.micMuted) ? "<font color='" + Theme.red + "'>MUTED</font>" : "<font color='" + (row.isMix && row.modelData.id === "stream" ? Theme.stream : Theme.you) + "'>" + Theme.levelText(row.youDb) + "</font>")
                              + (row.isMix ? "" : (row.streamMuted ? " · <font color='" + Theme.red + "'>stream muted</font>" : " · <font color='" + Theme.stream + "'>" + Theme.levelText(row.streamDb) + "</font>"))
                        font.family: Theme.monoFamily; font.pixelSize: Theme.px(9.5)
                    }
                }
                MouseArea {   // drag sideways: your level (linked: both)
                    x: 66; width: parent.width - 66 - 90; height: parent.height
                    preventStealing: true
                    cursorShape: Qt.SizeHorCursor
                    property real startX: 0
                    property real startPos: 0
                    onPressed: function(e) { startX = e.x; startPos = Theme.dbToPos(row.youDb); root.win.mixer.hold(true) }
                    onPositionChanged: function(e) {
                        if (!pressed) return
                        var db = Theme.posToDb(startPos + (e.x - startX) / 260)
                        if (row.isMix) root.win.edit("set_master", [row.modelData.id, db])
                        else root.win.mixer.set_level(row.modelData.id, "monitor", db)
                    }
                    onReleased: root.win.mixer.hold(false)
                    onCanceled: root.win.mixer.hold(false)
                }
                LinkGlyph {
                    visible: !row.isMix && !row.isMic
                    anchors.right: muteButton.left; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
                    width: 16; height: 16
                    linked: !!(row.ch && row.ch.linked)
                    color: row.ch && row.ch.linked ? Theme.you : Theme.dim
                    MouseArea { anchors.fill: parent; anchors.margins: -6; cursorShape: Qt.PointingHandCursor; onClicked: root.win.mixer.set_linked(row.modelData.id, !row.ch.linked) }
                }
                HudButton {
                    id: muteButton
                    anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
                    width: 30; height: 22; text: "M"; fontSize: 10
                    readonly property bool on: row.isMic ? root.win.micMuted : row.isMix ? row.youMuted : (row.youMuted && row.streamMuted)
                    tone: on ? Theme.red : Theme.text; checked: on
                    onClicked: {
                        if (row.isMic) root.win.mixer.set_mic_muted(!root.win.micMuted)
                        else if (row.isMix) root.win.mixer.set_mix_mute(row.modelData.id, !row.youMuted)
                        else { root.win.mixer.set_mute(row.modelData.id, "monitor", !on); root.win.mixer.set_mute(row.modelData.id, "stream", !on) }
                    }
                    Accessible.name: (row.isMix ? Theme.mixName(row.modelData.id) : row.isMic ? "Microphone" : row.ch.label) + ": mute"
                }
                Rectangle { anchors.bottom: parent.bottom; x: 12; width: parent.width - 24; height: 1; color: "#10d4eef6" }
            }
        }
    }
}
