// SPDX-License-Identifier: GPL-3.0-or-later
// A channel's card: its name and what plays in it, a dial for each mix (Listen and Broadcast), the link between them and
// the mutes. (ui_console.ChannelCard in the Python window.)
import QtQuick
import Sluice

Panel {
    id: root
    required property var channel
    property var levels: ({})        // the sound now: { "monitor": 0..1, "stream": 0..1 }
    property var mixer: null
    property real heldDb: NaN        // the level of a dial being held (for its linked partner)
    signal effectsRequested()
    signal menuRequested(Item from)
    signal whatRequested()     // a click on what plays (0.15.0-beta.29)
    signal renameRequested()   // a double-click on the name
    tone: channel.color || Theme.live
    padding: 14
    implicitHeight: 252   // (0.15.0-beta.19: 238 left the mute buttons on the card's bottom edge)
    property var sourceList: []     // [[PipeWire's name, the name people read], …] (Main.qml)
    property var appNames: ({})     // an app's key -> its name, from the programs installed (Main.qml)
    readonly property var mixIds: ["monitor", "stream"]
    readonly property string what: {
        var parts = []
        var devices = channel.devices || [], apps = channel.apps || []
        // (a device by its name, "Elgato Wave XLR Pro Multichannel Input", not PipeWire's id, 0.15.0-beta.21)
        for (var i = 0; i < devices.length; i++) {
            var named = root.sourceList.find(function(s) { return s[0] === devices[i] })
            parts.push(devices[i] === "" ? "Default mic" : named ? named[1] : devices[i])
        }
        // ("Baldur's Gate 3", not steam:1086940; a Steam game Sluice has no title for is "A Steam game", 0.15.0-beta.29)
        for (var j = 0; j < apps.length; j++) parts.push(root.appNames[apps[j]] || (apps[j].indexOf("steam:") === 0 ? "A Steam game" : apps[j]))
        return parts.join("  ·  ")
    }

    Row {
        id: head
        width: parent.width
        spacing: 10
        Rectangle {
            width: 32; height: 32
            radius: Theme.clean ? 16 : 3
            // (Glass: a stronger tint, as the card behind it is see-through: 0.15.0-beta.29)
            color: Theme.clean ? Qt.rgba(Qt.color(root.tone).r, Qt.color(root.tone).g, Qt.color(root.tone).b, Theme.frosted ? 0.38 : 0.22) : root.tone
            Text { anchors.centerIn: parent; text: root.channel.label.charAt(0).toUpperCase(); color: Theme.clean ? root.tone : "#0b0e13"; font.family: Theme.textFamily; font.pixelSize: Theme.px(15); font.weight: Font.Bold }
        }
        Column {
            width: parent.width - 32 - fx.width - more.width - 3 * 10
            spacing: 2
            Text {
                text: Theme.cased(root.channel.label); color: Theme.text; font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily; font.pixelSize: Theme.px(Theme.clean ? 16 : 15); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2; elide: Text.ElideRight; width: parent.width
                MouseArea { anchors.fill: parent; onDoubleClicked: root.renameRequested() }
            }
            Text {
                text: root.what || (root.channel.id === "desktop" ? "Every app on no other channel" : "Nothing yet · click to add apps")
                color: whatMouse.containsMouse ? Theme.text2 : Theme.dim; font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(12); elide: Text.ElideRight; width: parent.width
                MouseArea { id: whatMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.whatRequested() }
                Accessible.role: Accessible.Button
                Accessible.name: root.channel.label + ": what plays here"
            }
        }
        HudButton { id: fx; text: (root.channel.effects || []).length ? "FX " + root.channel.effects.length : "FX"; height: 32; onClicked: root.effectsRequested(); Accessible.name: root.channel.label + " effects" }
        HudButton { id: more; text: "⋯"; width: 36; height: 32; onClicked: root.menuRequested(more); Accessible.name: root.channel.label + ": more" }
    }
    Row {
        anchors.top: head.bottom; anchors.topMargin: 14
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: 44   // the link sits between the dials
        Repeater {
            model: root.mixIds
            Column {
                required property string modelData
                required property int index
                spacing: 2
                readonly property bool muted: !!(root.channel.mutes && root.channel.mutes[modelData])
                Dial {
                    objectName: "dial-" + root.channel.id + "-" + modelData   // (the drag test finds it by this)
                    width: 112; height: 112
                    anchors.horizontalCenter: parent.horizontalCenter
                    db: root.channel.levels ? (root.channel.levels[modelData] !== undefined ? root.channel.levels[modelData] : 0) : 0
                    live: root.levels[modelData] || 0
                    color: Theme.mixColor(modelData)
                    muteColor: modelData === "stream" ? Theme.mute : Theme.edgeHi
                    muted: parent.muted
                    linked: !!root.channel.linked
                    caption: Theme.mixName(modelData)
                    mixer: root.mixer
                    outsideHeld: root.channel.linked ? root.heldDb : NaN   // (a linked partner follows while one is held)
                    onMoved: function(db) { root.heldDb = db; if (root.mixer) root.mixer.set_level(root.channel.id, modelData, db) }
                    onHeld: function(on) { if (!on) root.heldDb = NaN }
                }
                Text { anchors.horizontalCenter: parent.horizontalCenter; text: Theme.cased(Theme.mixName(modelData)); color: Theme.mixTextColor(modelData); font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily; font.pixelSize: Theme.px(Theme.clean ? 12 : 10.5); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2 }
                Item { width: 1; height: 6 }
                Loader {
                    anchors.horizontalCenter: parent.horizontalCenter
                    sourceComponent: Theme.clean ? roundMute : hudMute
                    property string mixId: modelData
                    property bool isMuted: parent.muted
                }
            }
        }
    }
    Component {
        id: hudMute
        HudButton {
            width: 116; height: 34
            text: isMuted ? "Muted" : "Mute"
            tone: isMuted && mixId === "stream" ? Theme.mute : Theme.mixColor(mixId)  // a mute that leaves the stream is red
            checked: isMuted
            onClicked: if (root.mixer) root.mixer.set_mute(root.channel.id, mixId, !isMuted)
        }
    }
    Component {
        id: roundMute
        RoundButton {
            tone: mixId === "stream" ? Theme.mute : Theme.listen
            icon: mixId === "stream" ? "broadcast" : "headphones"
            name: Theme.mixName(mixId) + (isMuted ? ": unmute" : ": mute")
            checked: isMuted
            onClicked: if (root.mixer) root.mixer.set_mute(root.channel.id, mixId, !isMuted)
        }
    }
    // the link between the two dials
    Item {
        x: parent.width / 2 - 20; y: head.height + 14 + 34
        width: 40; height: 46
        activeFocusOnTab: true
        Accessible.role: Accessible.CheckBox
        Accessible.name: "Link Listen and Broadcast"
        Accessible.checked: !!root.channel.linked
        Keys.onSpacePressed: if (root.mixer) root.mixer.set_linked(root.channel.id, !root.channel.linked)
        Rectangle {
            anchors.horizontalCenter: parent.horizontalCenter
            width: 20; height: 20; rotation: Theme.clean ? 0 : 45
            radius: Theme.clean ? 10 : 2
            color: root.channel.linked ? Theme.text : "transparent"
            border.color: root.channel.linked ? Theme.text : Theme.edgeHi
            Text { anchors.centerIn: parent; rotation: Theme.clean ? 0 : -45; text: "∫"; color: root.channel.linked ? "#0b0e13" : Theme.dim; font.pixelSize: Theme.px(11)}
        }
        Text { anchors.bottom: parent.bottom; anchors.horizontalCenter: parent.horizontalCenter; text: Theme.cased(root.channel.linked ? "Linked" : "Link"); color: root.channel.linked ? Theme.text : Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(10)}
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: if (root.mixer) root.mixer.set_linked(root.channel.id, !root.channel.linked) }
    }
}
