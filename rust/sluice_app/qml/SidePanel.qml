// SPDX-License-Identifier: GPL-3.0-or-later
// The side panel (0.16.0-beta.10): the rest of the channel that is chosen. Beside the mixer in a wide window, over it in a narrower
// one (Enter, or the channel's name, opens it there; Escape or ✕ closes it).
import QtQuick
import QtQuick.Controls
import Sluice

Rectangle {
    id: root
    readonly property bool isSheet: over     // (over the mixer: Main's layoutProblems())
    property var win: null
    property bool over: false
    property string cid: win ? win.selected : ""
    readonly property bool isMic: win.micChannel !== null && cid === win.micChannel.id
    readonly property bool isOutput: cid === "output"
    readonly property var info: { win.settings; win.appList; return win.stripInfo(cid) }
    signal closed()
    signal menuAsked(var channel, Item from)
    color: over ? Theme.sheet : "#cc121315"
    MouseArea { anchors.fill: parent; acceptedButtons: Qt.AllButtons; onWheel: function(w) { w.accepted = root.over } }
    Rectangle { width: 1; height: parent.height; color: over ? Theme.edge : Theme.rule }
    PanelHead {
        id: head
        x: 20; y: 16; width: root.width - 40
        icon: root.info.icon; title: root.info.label
        sub: root.isMic ? root.win.micShort : root.isOutput ? "Everything, mixed" : root.info.long
        subOpens: root.isMic || (!root.isOutput && root.cid !== "desktop")
        more: !root.isOutput
        closes: root.over
        onSubClicked: { var c = root.win.channelById(root.cid); if (root.isMic) root.win.dialogs.openInputs(c); else root.win.dialogs.openWhat(c) }
        onMoreClicked: function(from) { root.menuAsked(root.win.channelById(root.cid), from) }
        onClosed: root.closed()
    }
    Flickable {
        id: scroller
        x: 8; y: head.y + head.height; width: root.width - 10; height: root.height - y - 6
        contentHeight: body.height + 14
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: scroller.contentHeight > scroller.height + 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff; width: 7 }
        Loader {
            id: body
            x: 12; width: root.width - 40
            sourceComponent: root.info.empty ? noMicPart : root.isMic ? micPart : root.isOutput ? outPart : root.cid !== "" ? channelPart : null
        }
    }
    onCidChanged: scroller.contentY = 0
    Component { id: noMicPart; Column {      // (0.16.0-beta.13)
        width: body.width; spacing: 12; topPadding: 18
        Words { width: parent.width; wrapMode: Text.WordWrap; text: "Nobody hears you yet: this channel has no microphone."; color: Theme.dim }
        HudButton { width: parent.width; height: Theme.px(36); icon: "mic"; checked: true; text: "Choose a microphone"; onClicked: root.win.dialogs.openInputs(root.win.channelById(root.cid)) }
    } }
    Component { id: micPart; MicPanel { win: root.win; width: body.width } }
    Component { id: outPart; OutputPanel { win: root.win; width: body.width } }
    Component { id: channelPart; ChannelPanel { win: root.win; cid: root.cid; width: body.width } }
}
