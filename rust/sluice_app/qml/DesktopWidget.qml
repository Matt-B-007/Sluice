// SPDX-License-Identifier: GPL-3.0-or-later
// A widget left on the desktop (ui_widgets in the Python window): a small window that stays on top, showing your
// microphone (click to mute), a channel's dial, a mix's level, or every channel's dial for one mix. Drag it to move it;
// right-click to close it.
import QtQuick
import QtQuick.Window
import Sluice

Window {
    id: root
    required property var spec
    required property int index
    property var mixer: null
    property var channels: []
    property var mixes: []
    property var levels: ({})
    property bool micMuted: false
    readonly property var channel: channels.find(function(c) { return c.id === spec.channel }) || null
    property var channelIds: []
    onChannelsChanged: {
        var ids = channels.map(function(c) { return c.id })
        if (ids.length !== channelIds.length || ids.some(function(x, i) { return x !== channelIds[i] })) channelIds = ids
    }
    Component.onCompleted: channelsChanged()
    readonly property string mixId: spec.mix || "stream"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
    color: "transparent"
    visible: true
    title: "Sluice widget"
    x: spec.x !== null && spec.x !== undefined ? spec.x : Screen.width - width - 40
    y: spec.y !== null && spec.y !== undefined ? spec.y : 80 + index * 40
    width: content.implicitWidth + 24
    height: content.implicitHeight + 24
    function edit(op, args) { if (mixer) mixer.edit(op, JSON.stringify(args)) }

    Rectangle {
        anchors.fill: parent
        radius: Theme.clean ? 18 : 2
        color: Theme.clean ? "#e61c1e24" : "#e60b0e13"
        border.color: Theme.edgeHi
    }
    MouseArea {
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        onPressed: function(e) { if (e.button === Qt.LeftButton) root.startSystemMove() }
        onClicked: function(e) { if (e.button === Qt.RightButton) root.edit("remove_widget", [root.index]) }
    }
    onXChanged: saveTimer.restart()
    onYChanged: saveTimer.restart()
    Timer { id: saveTimer; interval: 600; onTriggered: root.edit("move_widget", [root.index, root.x, root.y]) }

    Item {
        id: content
        anchors.centerIn: parent
        implicitWidth: loader.item ? loader.item.implicitWidth : 100
        implicitHeight: loader.item ? loader.item.implicitHeight : 100
        Loader {
            id: loader
            anchors.centerIn: parent
            sourceComponent: root.spec.kind === "mic" ? micWidget : root.spec.kind === "strip" ? stripWidget : dialWidget
        }
    }
    Component {
        id: micWidget
        MicRing {
            implicitWidth: 110; implicitHeight: 110
            muted: root.micMuted
            level: { var m = root.channels.find(function(c) { return (c.devices || []).length > 0 }); return m && root.levels[m.id] ? root.levels[m.id].stream : 0 }
            onClicked: root.mixer.set_mic_muted(!root.micMuted)
        }
    }
    Component {
        id: dialWidget
        Column {
            spacing: 2
            property bool isMix: root.spec.kind === "mix" || root.spec.kind === "dial" || !root.channel
            property var mixData: root.mixes.find(function(m) { return m.id === root.mixId }) || ({})
            Dial {
                width: 110; height: 110
                anchors.horizontalCenter: parent.horizontalCenter
                db: parent.isMix ? (parent.mixData.gain_db || 0) : (root.channel.levels[root.mixId] || 0)
                live: parent.isMix ? 0 : (root.levels[root.channel.id] ? root.levels[root.channel.id][root.mixId] || 0 : 0)
                color: Theme.mixColor(root.mixId)
                muted: parent.isMix ? !!parent.mixData.mute : !!(root.channel.mutes && root.channel.mutes[root.mixId])
                caption: Theme.mixName(root.mixId)
                onMoved: function(db) {
                    if (parent.isMix) root.edit("set_master", [root.mixId, db])
                    else root.mixer.set_level(root.channel.id, root.mixId, db)
                }
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: Theme.cased((parent.isMix ? "" : root.channel.label + " · ") + Theme.mixName(root.mixId))
                color: Theme.mixTextColor(root.mixId); font.family: Theme.textFamily; font.pixelSize: Theme.px(11); font.weight: Font.DemiBold
            }
        }
    }
    Component {
        id: stripWidget
        Row {
            spacing: 4
            Repeater {
                // (made from the channels' ids, so a dial keeps its drag: see Main.qml's channelIds, 0.15.0-beta.20)
                model: root.channelIds
                Column {
                    required property string modelData
                    readonly property var ch: root.channels.find(function(c) { return c.id === modelData }) || ({ id: modelData, label: "", levels: {} })
                    Dial {
                        width: 74; height: 74
                        db: (ch.levels || {})[root.mixId] || 0
                        live: root.levels[ch.id] ? root.levels[ch.id][root.mixId] || 0 : 0
                        color: Theme.mixColor(root.mixId)
                        muted: !!(ch.mutes && ch.mutes[root.mixId])
                        caption: ch.label
                        onMoved: function(db) { root.mixer.set_level(ch.id, root.mixId, db) }
                    }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: ch.label; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(10) }
                }
            }
        }
    }
}
