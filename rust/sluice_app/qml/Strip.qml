// SPDX-License-Identifier: GPL-3.0-or-later
// A channel in the mixer (0.16.0-beta.10): its picture and name, what plays in it, You's and Stream's sliders with the sound in
// them, their numbers and their mutes. Click it to choose it: the side panel shows the rest. `channel` "output" is
// everything, mixed.
import QtQuick
import Sluice

FocusScope {
    id: root
    property var win: null
    property string channel: ""
    property bool small: false              // (a low window: no second line under the name, no words under the mutes)
    readonly property var info: { win.settings; win.appList; return win.stripInfo(channel) }
    readonly property bool chosen: win.selected === channel
    // (Main draws the numbers beside the sliders by these)
    readonly property real laneTop: lanes.y
    readonly property real laneHeight: lanes.height
    signal opened()
    objectName: "strip-" + channel
    Accessible.role: Accessible.Grouping
    Accessible.name: info.label
    TapHandler { onTapped: { root.win.choose(root.channel); root.forceActiveFocus() } }
    TapHandler { onDoubleTapped: function(p) { if (p.position.y < lanes.y && !root.info.fixed) root.win.dialogs.openRename(root.win.channelById(root.channel)) } }
    HoverHandler { id: over }
    Keys.onReturnPressed: opened()

    Rectangle {
        anchors.fill: parent
        radius: 12
        color: root.chosen ? "#10ffffff" : over.hovered ? "#07ffffff" : "transparent"
        border.color: root.chosen ? "#1cffffff" : "transparent"
    }
    Icon { id: picture; anchors.horizontalCenter: parent.horizontalCenter; y: root.small ? 9 : 14; name: root.info.icon; size: 18; color: root.chosen ? Theme.text : "#b4b5b9" }
    Words {
        id: title
        anchors.horizontalCenter: parent.horizontalCenter; y: picture.y + picture.height + (root.small ? 5 : 8)
        width: Math.min(implicitWidth, root.width - 8); elide: Text.ElideRight
        text: root.info.label; size: 14; weight: 2
    }
    Words {
        id: what
        visible: !root.small
        anchors.horizontalCenter: parent.horizontalCenter; y: title.y + title.height
        width: Math.min(implicitWidth, root.width - 8); elide: Text.ElideRight
        text: root.info.sub; size: 12
        color: root.info.alert ? Theme.streamText : root.info.apps && whatMouse.containsMouse ? Theme.text : Theme.dim
        // (the apps' line opens the apps)
        MouseArea { id: whatMouse; anchors.fill: parent; enabled: root.info.apps; hoverEnabled: true; cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
            onClicked: { root.win.choose(root.channel); root.win.dialogs.openWhat(root.win.channelById(root.channel)) } }
    }
    Row {
        id: lanes
        anchors.horizontalCenter: parent.horizontalCenter
        y: (root.small ? title.y + title.height + 12 : what.y + what.height + 16)
        height: Math.max(40, numbers.y - y - 11)
        Repeater {
            model: ["monitor", "stream"]
            Fader {
                required property string modelData
                win: root.win; channel: root.channel; which: modelData
                height: lanes.height
                caption: root.info.label
                muted: modelData === "stream" ? root.info.streamMuted : root.info.youMuted
                live: root.win.liveOf(root.channel, modelData)
                onTypeAsked: (modelData === "stream" ? streamNumber : youNumber).type()
            }
        }
    }
    Item {
        id: numbers
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(Math.max(80, Theme.px(82)), root.width - 12); height: 18
        y: mutes.y - height - 11
        LevelNumber { id: youNumber; width: 34; height: parent.height; win: root.win; channel: root.channel; which: "monitor"; muted: root.info.youMuted; caption: root.info.label }
        LevelNumber { id: streamNumber; x: parent.width - 34; width: 34; height: parent.height; win: root.win; channel: root.channel; which: "stream"; muted: root.info.streamMuted; caption: root.info.label }
        Icon { visible: root.info.linked && numbers.width >= Theme.px(80); anchors.centerIn: parent; name: "link"; size: 11; color: Theme.dim }
    }
    MutePair {
        id: mutes
        anchors.horizontalCenter: parent.horizontalCenter
        width: Math.min(92, root.width - 6)
        y: root.height - height - (root.small ? 10 : 12 + captions.height + 5)
        win: root.win; channel: root.channel; caption: root.info.label
        youMuted: root.info.youMuted; streamMuted: root.info.streamMuted; locked: root.info.locked
    }
    Row {
        id: captions
        visible: !root.small
        x: mutes.x; y: mutes.y + mutes.height + 5
        Repeater { model: ["You", "Stream"]; Words { required property string modelData; width: mutes.width / 2; horizontalAlignment: Text.AlignHCenter; text: modelData; size: 11.5; color: Theme.dim } }
    }
}
