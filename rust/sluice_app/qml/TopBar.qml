// SPDX-License-Identifier: GPL-3.0-or-later
// The top of the window (0.16.0-beta.10): the logo, the search (Ctrl+K), Mixer and Settings, an update when there is one, and On
// air: a coral dot and how long you have been live while OBS streams or records, "Get ready" before that, in yellow while something
// is to be fixed (0.16.0-beta.18; click: the panel).
import QtQuick
import Sluice

Item {
    id: root
    property int tab: 0
    property bool narrow: false             // (rows: a cog in place of the two tabs)
    property bool small: false              // (the search is a button)
    property var update: ({})
    property string airState: ""            // "streaming", "recording" or ""
    property string obsStatus: ""           // OBS's own: "connected", "wrong-password" or anything else
    property string liveFor: ""             // "1:24:10"
    property bool attention: false          // (something is to be fixed)
    property bool demo: false
    signal tabChosen(int index)
    signal searchAsked()
    signal openOnAir()
    signal updateClicked()
    signal demoClicked()
    height: small ? 46 : 52
    Mark { id: logo; x: 16; anchors.verticalCenter: parent.verticalCenter; width: root.small ? 22 : 24; height: width }
    Words { id: name; visible: root.width >= 340; x: logo.x + logo.width + 10; anchors.verticalCenter: parent.verticalCenter; text: "Sluice"; size: 14; weight: 2 }
    readonly property real findX: name.visible ? name.x + name.width + 16 : logo.x + logo.width + 12
    Item {   // the search
        id: find
        readonly property string text: "Search"
        signal clicked()
        onClicked: root.searchAsked()
        x: root.findX; anchors.verticalCenter: parent.verticalCenter
        width: root.small ? 34 : Math.min(410, root.width * 0.34); height: root.small ? 30 : 34
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: "Search channels, apps and settings"
        Keys.onReturnPressed: clicked()
        Keys.onSpacePressed: clicked()
        Rectangle { anchors.fill: parent; radius: 9; color: findMouse.containsMouse ? "#16ffffff" : "#0cffffff"; border.color: find.activeFocus ? Theme.text : "#14ffffff" }
        Icon { x: root.small ? 9 : 12; anchors.verticalCenter: parent.verticalCenter; name: "search"; size: 15; color: Theme.dim }
        Words { visible: !root.small; x: 21 + Theme.px(15); width: keys.x - x - 8; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: "Search channels, apps and settings"; color: Theme.dim }
        Row { id: keys; visible: !root.small; anchors.right: parent.right; anchors.rightMargin: 7; anchors.verticalCenter: parent.verticalCenter; spacing: 4; Key { text: "Ctrl" } Key { text: "K" } }
        MouseArea { id: findMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: find.clicked() }
    }
    Row {
        id: tabs
        visible: !root.narrow
        // (in the middle of the room between the search and what is on the right)
        x: root.small ? rightSide.x - width - 14 : (find.x + find.width + rightSide.x - width) / 2
        anchors.verticalCenter: parent.verticalCenter; spacing: 2
        Repeater {
            model: ["Mixer", "Settings"]
            Item {
                id: tabItem
                required property string modelData
                required property int index
                readonly property string text: modelData
                signal clicked()
                onClicked: root.tabChosen(index)
                width: tabWords.implicitWidth + 36; height: 32
                activeFocusOnTab: true
                Accessible.role: Accessible.PageTab
                Accessible.name: modelData
                Accessible.selected: root.tab === index
                Keys.onSpacePressed: clicked()
                Keys.onReturnPressed: clicked()
                Rectangle { anchors.fill: parent; radius: 8; color: root.tab === tabItem.index ? Theme.chosen : tabMouse.containsMouse ? Theme.hover : "transparent"; border.color: tabItem.activeFocus ? Theme.dim : "transparent" }
                Words { id: tabWords; anchors.centerIn: parent; text: tabItem.modelData; weight: root.tab === tabItem.index ? 1 : 0; color: root.tab === tabItem.index ? "#ffffff" : "#c9cacd" }
                MouseArea { id: tabMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: tabItem.clicked() }
            }
        }
    }
    Row {
        id: rightSide
        anchors.right: parent.right; anchors.rightMargin: root.narrow ? 6 : 12; anchors.verticalCenter: parent.verticalCenter
        spacing: 6
        HudButton { visible: root.demo && !root.small; anchors.verticalCenter: parent.verticalCenter; height: 28; text: "Demo"; onClicked: root.demoClicked() }
        HudButton {
            visible: root.update.state === "available" || root.update.state === "ready"
            anchors.verticalCenter: parent.verticalCenter
            height: 28; icon: "download"; checked: true
            text: root.narrow ? "" : root.update.state === "ready" ? "Update ready" : "Update"
            Accessible.name: root.update.state === "ready" ? "An update is ready" : "Sluice " + (root.update.version || "") + " is out"
            onClicked: root.updateClicked()
        }
        Item {   // On air
            id: air
            readonly property bool live: root.airState !== ""
            readonly property string text: root.airState === "recording" ? (root.small ? "Rec " : "Recording ") + root.liveFor : root.airState === "streaming" ? "Live " + root.liveFor : "Get ready"
            signal clicked()
            onClicked: root.openOnAir()
            anchors.verticalCenter: parent.verticalCenter
            width: airWords.implicitWidth + 31; height: 30
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: air.live ? "On air: " + text : root.attention ? "Get ready: something is to be fixed" : root.obsStatus === "connected" ? "Get ready: OBS is connected, off air" : "Get ready: OBS is not connected"
            Keys.onReturnPressed: clicked()
            Keys.onSpacePressed: clicked()
            Rectangle { anchors.fill: parent; radius: 8; color: airMouse.containsMouse ? Theme.hover : "transparent"; border.color: air.activeFocus ? Theme.dim : "transparent" }
            Icon { visible: root.attention && !air.live; x: 5; anchors.verticalCenter: parent.verticalCenter; name: "triangle-alert"; size: 14; color: Theme.yellow }
            Rectangle {   // (filled: live; a bright ring: OBS is connected; a faint one: it is not)
                visible: !(root.attention && !air.live)
                x: 8; anchors.verticalCenter: parent.verticalCenter; width: 7; height: 7; radius: 4
                color: air.live ? Theme.stream : "transparent"
                border.color: air.live ? "transparent" : root.obsStatus === "connected" ? Theme.dim : Theme.faint
            }
            Words { id: airWords; x: 23; anchors.verticalCenter: parent.verticalCenter; text: air.text; weight: air.live || root.attention ? 1 : 0; color: air.live || root.attention ? Theme.text : Theme.text2 }
            MouseArea { id: airMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: air.clicked() }
        }
        HudButton {
            visible: root.narrow
            anchors.verticalCenter: parent.verticalCenter
            flat: true; height: 32; width: 34
            icon: root.tab === 0 ? "settings" : "arrow-left"
            objectName: "other-tab"
            onClicked: root.tabChosen(root.tab === 0 ? 1 : 0)
            Accessible.name: root.tab === 0 ? "Settings" : "Back to the mixer"
        }
    }
    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.rule }
}
