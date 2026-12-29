// SPDX-License-Identifier: GPL-3.0-or-later
// The side panel of a channel (0.16.0-beta.10): its two levels in dB, its apps, its effects, and whether the
// two move together.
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
    // (as the engine lowers: the Music channel, or one with "music" in its name)
    readonly property bool isMusic: cid === "music" || (channel.label || "").toLowerCase().indexOf("music") >= 0
    readonly property var effects: (channel.effects || []).filter(function(e) { return !e.bypass && e.type !== "limiter" })
    Item { width: 1; height: 16 }
    // (0.16.0-beta.17: the numbers. It had the strip's two sliders a second time, and its effects only in the menu)
    Item {
        width: root.width; height: Theme.px(22)
        Words { text: "Level"; size: 12; weight: 1; color: Theme.dim }
        Words { x: parent.width - Theme.px(74) - width; text: "Now"; size: 12; color: Theme.dim }
        Words { anchors.right: parent.right; text: "Set to"; size: 12; color: Theme.dim }
    }
    Repeater {
        model: ["monitor", "stream"]
        Item {
            id: level
            required property string modelData
            readonly property bool isStream: modelData === "stream"
            readonly property bool muted: isStream ? root.info.streamMuted : root.info.youMuted
            width: root.width; height: Theme.px(26)
            Words { anchors.verticalCenter: parent.verticalCenter; text: level.isStream ? "Stream" : "You"; color: level.isStream ? Theme.streamText : Theme.text }
            Words { x: parent.width - Theme.px(74) - width; anchors.verticalCenter: parent.verticalCenter; text: level.muted ? "Off" : root.win.nowWords(root.cid, level.modelData, false); color: level.muted ? Theme.dim : Theme.text }
            LevelNumber { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; win: root.win; channel: root.cid; which: level.modelData; muted: level.muted; inDb: true; caption: root.info.label }
        }
    }
    Item { width: 1; height: 12 }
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
            text: root.win.shortName(modelData.name)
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
    Item { width: 1; height: 12 }
    Rectangle { width: root.width; height: 1; color: Theme.line }
    Words { topPadding: 16; bottomPadding: 6; text: "Effects"; size: 12; weight: 1; color: Theme.dim }
    Repeater {
        model: root.effects
        PanelLine { required property var modelData; icon: "sliders-horizontal"; text: root.win.effectWords[modelData.type] || modelData.type; opens: true; onClicked: root.win.openTuning(root.channel) }
    }
    PanelLine { icon: "plus"; text: root.effects.length ? "Change effects" : "Add an effect"; onClicked: root.win.openTuning(root.channel) }
    Item { width: 1; height: 12 }
    Rectangle { width: root.width; height: 1; color: Theme.line }
    Item { width: 1; height: 4 }
    component Switched: Item {
        id: line
        property string name: ""
        property string note: ""
        default property alias control: holder.data
        width: root.width; height: Math.max(Theme.px(42), said.height + 14)
        Column {
            id: said
            anchors.verticalCenter: parent.verticalCenter; width: parent.width - holder.width - 10
            Words { width: parent.width; wrapMode: Text.WordWrap; text: line.name }
            Words { visible: line.note !== ""; width: parent.width; wrapMode: Text.WordWrap; text: line.note; size: 12; color: Theme.dim }
        }
        Item { id: holder; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: childrenRect.width; height: childrenRect.height }
    }
    Switched { visible: root.isMusic; name: "Lower while I talk"; note: "For you and your viewers"
        SluiceSwitch { checked: !!root.win.settings.duck_music; onToggled: root.win.mixer.choose_setting("duck_music", JSON.stringify(checked)); Accessible.name: "Lower music while I talk" } }
    Switched { name: "Move You and Stream together"
        SluiceSwitch { checked: !!root.channel.linked; onToggled: root.win.mixer.set_linked(root.cid, checked); Accessible.name: "Move You and Stream together" } }
}
