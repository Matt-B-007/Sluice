// SPDX-License-Identifier: GPL-3.0-or-later
// The side panel of a channel (0.16.0-beta.10): its two levels with their dB, whether they move together, and its apps.
import QtQuick
import Sluice

Column {
    id: root
    property var win: null
    property string cid: ""
    readonly property var channel: { win.settings; return win.channelById(cid) }
    readonly property var info: { win.settings; win.appList; return win.stripInfo(cid) }
    readonly property var apps: { win.settings; win.appList; win.appNames; return win.appsOf(channel) }
    spacing: 0
    Item { width: 1; height: 18 }
    Repeater {
        model: ["monitor", "stream"]
        Item {
            id: level
            required property string modelData
            readonly property bool isStream: modelData === "stream"
            readonly property bool muted: isStream ? root.info.streamMuted : root.info.youMuted

            width: root.width; height: Theme.px(26) + 22 + Theme.px(16) + 18
            Words { y: 6; text: level.isStream ? "Stream" : "You"; weight: 1; color: level.isStream ? Theme.streamText : Theme.text }
            LevelNumber { id: number; anchors.right: parent.right; win: root.win; channel: root.cid; which: level.modelData; muted: level.muted; size: 20; percent: true; caption: root.info.label }
            Fader { id: slider; y: Theme.px(26); width: parent.width; upright: false; win: root.win; channel: root.cid; which: level.modelData; muted: level.muted; live: root.win.liveOf(root.cid, level.modelData); caption: root.info.label
                objectName: "panel-" + root.cid + "-" + level.modelData
                onTypeAsked: number.type() }
            // (the sound's own number is read five times a second, so it can be read at all)
            property string said: ""
            Timer { interval: 200; repeat: true; triggeredOnStart: true; running: level.visible && root.win.showingSound; onTriggered: { var d = root.win.nowDb(root.cid, level.modelData); level.said = level.muted ? "Muted" : d <= -60 ? "No sound" : "Now " + Math.round(d).toString().replace("-", "−") + " dB" } }
            Words { y: slider.y + 24; text: level.said; size: 12; color: Theme.dim }
            Words { y: slider.y + 24; anchors.right: parent.right; text: "Set to " + Theme.dbText(root.win.levelShown(root.cid, level.modelData)); size: 12; color: Theme.dim }
        }
    }
    Rectangle { width: root.width; height: 1; color: Theme.line }
    Item {
        width: root.width; height: Theme.px(48)
        Words { anchors.verticalCenter: parent.verticalCenter; text: "Move together" }
        SluiceSwitch { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; checked: !!root.channel.linked; onToggled: root.win.mixer.set_linked(root.cid, checked); Accessible.name: "Move You and Stream together" }
    }
    Rectangle { width: root.width; height: 1; color: Theme.line }
    // its inputs, when it has any (a second microphone, a capture card)
    Words { visible: (root.channel.devices || []).length > 0; topPadding: 18; bottomPadding: 6; text: "Inputs"; size: 12; weight: 1; color: Theme.dim }
    Repeater {
        model: root.channel.devices || []
        PanelLine { required property string modelData; icon: "mic"; text: modelData === "" ? "Your default microphone" : root.win.sourceName(modelData); onClicked: root.win.dialogs.openInputs(root.channel) }
    }
    Words { topPadding: 18; bottomPadding: 6; text: "Apps"; size: 12; weight: 1; color: Theme.dim }
    Words {
        visible: root.cid === "desktop" && root.apps.length === 0 || root.apps.length === 0
        width: root.width; wrapMode: Text.WordWrap; bottomPadding: 6
        text: root.cid === "desktop" ? "Every app that is on no other channel plays here." : "None yet. An app you add plays here wherever it starts."
        color: Theme.dim
    }
    Repeater {
        model: root.apps.slice(0, root.apps.length > 5 ? 4 : 5)
        PanelLine {
            id: appLine
            required property var modelData
            readonly property bool playing: modelData.playing
            icon: playing ? "circle-play" : "app-window"
            text: modelData.name
            tail: hot ? "" : playing ? "Playing" : ""
            onClicked: root.win.dialogs.openWhat(root.channel)
            HudButton {
                visible: appLine.hot && root.cid !== "desktop"
                flat: true; icon: "x"; width: 24; height: 24; fontSize: 12
                onClicked: root.win.edit("assign_app", [appLine.modelData.key, ""])
                Accessible.name: "Take " + appLine.modelData.name + " off " + root.info.label
            }
        }
    }
    PanelLine { visible: root.apps.length > 5; icon: "ellipsis"; text: (root.apps.length - 4) + " more"; opens: true; onClicked: root.win.dialogs.openApps(root.channel) }
    PanelLine { visible: root.cid !== "desktop"; icon: "plus"; text: "Add an app"; onClicked: root.win.dialogs.openApps(root.channel) }
}
