// SPDX-License-Identifier: GPL-3.0-or-later
// The two mutes of a channel (0.16.0-beta.10): headphones for You, the broadcast mark for Stream. White or coral: muted.
import QtQuick
import Sluice

Row {
    id: root
    property var win: null
    property string channel: ""
    property string caption: ""
    property bool youMuted: false
    property bool streamMuted: false
    property bool locked: false             // (the microphone, muted everywhere: each on its own says nothing then)
    height: 32
    opacity: locked ? 0.5 : 1
    Repeater {
        model: ["monitor", "stream"]
        Item {
            id: half
            required property string modelData
            readonly property bool isStream: modelData === "stream"
            readonly property bool off: isStream ? root.streamMuted : root.youMuted
            readonly property string text: ""   // (for the robot, which names what it presses)
            objectName: "mute-" + root.channel + "-" + modelData
            signal clicked()
            width: root.width / 2; height: root.height
            enabled: !root.locked
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.checkable: true
            Accessible.checked: off
            Accessible.name: root.caption + ": " + (off ? "unmute" : "mute") + (isStream ? " on your stream" : " in your headphones")
            onClicked: { root.win.choose(root.channel); root.win.setMuted(root.channel, modelData, !off) }
            Keys.onSpacePressed: clicked()
            Keys.onReturnPressed: clicked()
            // (a rounded box twice as wide, of which each half shows its own rounded end)
            Item {
                anchors.fill: parent; clip: true
                Rectangle {
                    x: half.isStream ? -half.width : 0; width: half.width * 2; height: half.height
                    radius: 8; border.color: "#050506"
                    gradient: half.off ? null : raised
                    color: half.isStream ? Theme.stream : Theme.text
                    Gradient { id: raised
                        GradientStop { position: 0; color: area.containsMouse ? "#323338" : "#282a2d" }
                        GradientStop { position: 1; color: area.containsMouse ? "#26272b" : "#1b1c1f" }
                    }
                    Rectangle { visible: half.off && area.containsMouse; anchors.fill: parent; radius: 8; color: "#18000000" }
                }
                Rectangle { visible: half.isStream && !half.off && !root.youMuted; width: 1; height: parent.height; color: "#050506" }
            }
            Rectangle { visible: half.activeFocus && half.byKeys; anchors.fill: parent; anchors.margins: 2; radius: 6; color: "transparent"; border.color: half.off ? Theme.ink : Theme.text }
            Icon {
                anchors.centerIn: parent
                size: 15
                name: half.isStream ? (half.off ? "radio-off" : "radio") : (half.off ? "headphone-off" : "headphones")
                color: half.off ? Theme.ink : half.isStream ? Theme.streamText : Theme.text
            }
            property bool byKeys: false
            property bool byMouse: false
            onActiveFocusChanged: { byKeys = activeFocus && !byMouse; byMouse = false; if (activeFocus) root.win.choose(root.channel) }
            MouseArea {
                id: area
                anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                onPressed: half.byMouse = !half.activeFocus
                onClicked: { half.forceActiveFocus(); half.clicked() }
            }
        }
    }
}
