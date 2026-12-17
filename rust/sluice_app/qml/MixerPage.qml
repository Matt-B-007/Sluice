// SPDX-License-Identifier: GPL-3.0-or-later
// The mixer (0.16.0-beta.1): sound comes in on the left (the mic card), is mixed in the middle (the channels' cards, one
// size, on an 8 px grid) and goes out on the right (Output). In a compact window everything is the same, smaller: cards
// 144 × 210, gaps 12. More channels than fit scroll.
import QtQuick
import QtQuick.Controls
import Sluice

Item {
    id: root
    property var win: null                  // Main: channels, levels, the mixer and the dialogs
    property bool compact: false
    property string selected: ""
    property bool advancedOpen: false
    property string hearState: "idle"
    property bool hearing: false
    property var obs: ({})
    signal chooseChannel(string id)
    signal menuAsked(var channel, Item from)
    readonly property real gap: compact ? 12 : 16
    readonly property real cardW: compact ? 144 : 192
    readonly property real cardH: compact ? Math.max(196, Math.min(230, (height - gap) / 2)) : Math.max(260, Math.min(300, (height - gap) / 2))
    readonly property real micW: compact ? 256 : 384
    readonly property real outW: cardW
    readonly property alias micCard: mic
    readonly property var micLevels: {
        var l = win.micChannel ? (win.levels[win.micChannel.id] || {}) : {}
        return { monitor: l.monitor || 0, stream: l.stream || 0, __in: win.levels.__in, __out: win.levels.__out }
    }
    readonly property alias output: out
    MicCard {
        id: mic
        width: root.micW; height: root.height
        compact: root.compact
        channel: root.win.micChannel
        mixer: root.win.mixer
        levels: root.micLevels
        micMuted: root.win.micMuted
        activity: root.win.engineLive.activity || ({})
        sourceList: root.win.sourceList
        advancedOpen: root.advancedOpen
        voiceTick: root.win.settingsTick
        hearState: root.hearState
        onAdvancedRequested: root.win.toggleAdvanced(root.win.micChannel)
        onInputsRequested: if (root.win.micChannel) root.win.dialogs.openInputs(root.win.micChannel)
        onTuneRequested: root.win.tuneMic()
        onHearRequested: root.win.hearMyself()
    }
    Flickable {
        id: cards
        x: root.micW + root.gap
        width: root.width - root.micW - root.outW - 2 * root.gap
        height: root.height
        contentHeight: grid.height
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
        Grid {
            id: grid
            readonly property int cols: Math.max(1, Math.floor((cards.width + root.gap) / (root.cardW + root.gap)))
            columns: cols
            spacing: root.gap
            Repeater {
                model: root.win.channelIds.filter(function(id) { return !root.win.micChannel || id !== root.win.micChannel.id })
                ChannelCard {
                    required property string modelData
                    required property int index
                    width: root.cardW; height: root.cardH
                    channel: root.win.channelById(modelData)
                    number: index + 1
                    levels: root.win.levels[modelData] || ({})
                    mixer: root.win.mixer
                    sourceList: root.win.sourceList
                    appNames: root.win.appNames
                    selected: root.selected === modelData
                    alwaysDetail: root.compact
                    onChosen: root.chooseChannel(modelData)
                    onMenuRequested: function(from) { root.menuAsked(channel, from) }
                    onWhatRequested: root.win.dialogs.openWhat(channel)
                    onRenameRequested: root.win.dialogs.openRename(channel)
                }
            }
            Card {
                width: root.cardW; height: root.cardH
                dashed: true
                Text {
                    anchors.centerIn: parent
                    text: "+ Channel"
                    color: addMouse.containsMouse ? Theme.you : Theme.text2
                    font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                }
                MouseArea { id: addMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.win.addSheet.open() }
                Accessible.role: Accessible.Button
                Accessible.name: "Add a channel"
            }
        }
    }
    OutputCard {
        id: out
        x: root.width - root.outW
        width: root.outW
        height: Math.min(root.height, 2 * root.cardH + root.gap)
        compact: root.compact
        you: root.win.mixById("monitor")
        stream: root.win.mixById("stream")
        mixer: root.win.mixer
        sinks: root.win.sinkList
        hearing: root.hearing
        obsConnected: root.obs.status === "connected"
        youLive: root.win.mixLive("monitor")
        streamLive: root.win.mixLive("stream")
        onHearToggled: root.win.toggleHear()
    }
}
