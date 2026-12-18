// SPDX-License-Identifier: GPL-3.0-or-later
// The top bar (0.16.0-beta.1): the name, the two tabs (Mixer and System; the Voice tab went into the mic card), an update
// when there is one, and On air: lit orange while OBS streams or records (click: the On Air panel).
import QtQuick
import Sluice

Item {
    id: root
    property int tab: 0
    property var tabs: ["Mixer", "System"]
    property real tabsX: 0
    property bool small: false
    property var update: ({})
    // (0.16.0-beta.2: was "onAir", a name QML can take for a handler of a signal "air")
    property string airState: ""             // "streaming", "recording" or ""
    property bool obsUp: false
    property bool demo: false
    signal tabChosen(int index)
    signal openOnAir()
    signal updateClicked()
    signal demoClicked()
    height: 56
    Text {
        x: 0; anchors.verticalCenter: parent.verticalCenter
        text: "SLUICE"
        color: Theme.you
        font.family: Theme.textFamily; font.pixelSize: Theme.px(root.small ? 12 : 14); font.letterSpacing: root.small ? 4.4 : 5.9
    }
    Row {
        x: root.tabsX
        visible: !root.small
        anchors.verticalCenter: parent.verticalCenter
        spacing: 28
        Repeater {
            model: root.tabs
            Item {
                required property string modelData
                required property int index
                width: label.implicitWidth; height: 30
                activeFocusOnTab: true
                Accessible.role: Accessible.PageTab
                Accessible.name: modelData
                Accessible.selected: root.tab === index
                Keys.onSpacePressed: root.tabChosen(index)
                Keys.onReturnPressed: root.tabChosen(index)
                Text {
                    id: label
                    anchors.verticalCenter: parent.verticalCenter
                    text: modelData
                    color: root.tab === index ? Theme.you : (tabMouse.containsMouse ? Theme.text2 : Theme.dim)
                    font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
                }
                Rectangle { visible: root.tab === index; anchors.bottom: parent.bottom; width: parent.width; height: 2; color: Theme.you }
                Rectangle { visible: parent.activeFocus; anchors.fill: parent; anchors.margins: -4; color: "transparent"; border.color: Theme.dim; radius: 2 }
                MouseArea { id: tabMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.tabChosen(index) }
            }
        }
    }
    Row {
        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
        spacing: 10
        // (0.16.0-beta.2) a narrow window has no tabs: this goes to System and back (it could only be reached with Ctrl+,
        // and never left), and the update shows here too, shorter
        HudButton {
            visible: root.small
            height: 24; text: root.tab === 0 ? "System" : "‹ Mixer"
            onClicked: root.tabChosen(root.tab === 0 ? 1 : 0)
            Accessible.name: root.tab === 0 ? "Show System" : "Back to the mixer"
        }
        HudButton {
            visible: root.demo && !root.small
            height: 24; text: "Demo"
            onClicked: root.demoClicked()
        }
        HudButton {
            visible: root.update.state === "available" || root.update.state === "ready"
            height: 24
            text: root.small ? "Update" : root.update.state === "ready" ? "Update ready" : "Update " + (root.update.version || "")
            tone: Theme.you
            onClicked: root.updateClicked()
        }
        Rectangle {   // On air
            id: air
            width: airText.implicitWidth + 20; height: 22; radius: 2
            readonly property bool live: root.airState !== ""
            color: live ? Theme.stream : "transparent"
            border.color: live ? Theme.stream : (root.obsUp ? "#88ff8a2a" : Theme.edge)
            Text {
                id: airText
                anchors.centerIn: parent
                text: root.airState === "recording" ? "● Recording" : root.airState === "streaming" ? "● On air" : root.obsUp ? "○ Off air" : "○ OBS"
                color: air.live ? Theme.bg : (root.obsUp ? Theme.stream : Theme.dim)
                font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
            }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.openOnAir() }
            Accessible.role: Accessible.Button
            Accessible.name: "On Air panel: " + airText.text.replace(/[●○] /, "")
        }
    }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: "#33d4eef6" }
}
