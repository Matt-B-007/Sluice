// SPDX-License-Identifier: GPL-3.0-or-later
// The line at the bottom (0.16.0-beta.10): what is wrong, or what your viewers hear (0.16.0-beta.18), or how the sound is; what is on for a
// moment (hearing one part only, your stream); and Mute me, in the same place whatever is open.
import QtQuick
import Sluice

Rectangle {
    id: root
    property var win: null
    readonly property bool narrow: win.layout === "rows"
    readonly property bool temporary: win.solo !== "" || win.hearing
    readonly property var viewers: win.viewers
    // (what is wrong comes before it)
    readonly property bool telling: !temporary && !!viewers.known && win.soundRuns && win.fixes.length === 0 && (!win.health.state || win.health.state === "ok")
    height: narrow ? 40 : win.height < 540 ? 36 : 44
    color: Theme.panel
    Rectangle { width: parent.width; height: 1; color: Theme.rule }
    Item {
        id: said
        readonly property string text: words.text
        signal clicked()
        onClicked: { if (root.win.solo !== "") root.win.setSolo(""); else if (root.win.hearing) root.win.toggleHear(); else if (root.win.fixes.length && root.win.soundRuns) root.win.openFixes(); else if (root.telling) root.win.act("onair"); else { root.win.tab = 1; root.win.settingsPage.section = 0 } }
        x: 10; height: parent.height
        width: Math.min(root.width - 20 - (right.visible ? right.width + 10 : 0), words.implicitWidth + (root.telling ? list.implicitWidth + 5 : 0) + more.implicitWidth + 44)
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: words.text + (root.telling ? " " + list.text : "") + ". " + more.text
        Keys.onReturnPressed: clicked()
        Keys.onSpacePressed: clicked()
        Rectangle { anchors.fill: parent; anchors.topMargin: 6; anchors.bottomMargin: 5; radius: 7; color: saidMouse.containsMouse ? Theme.hover : "transparent"; border.color: said.activeFocus ? Theme.dim : "transparent" }
        Icon { id: picture; x: 8; anchors.verticalCenter: parent.verticalCenter; name: root.temporary ? "ear" : root.telling && !root.viewers.you ? "mic-off" : root.win.healthIcon; color: root.temporary ? Theme.yellow : root.telling && !root.viewers.you ? (root.viewers.live ? Theme.streamText : Theme.dim) : root.win.healthColor }
        Words {
            id: words
            x: 14 + Theme.px(18); anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth, said.width - x); elide: Text.ElideRight
            text: root.win.solo !== "" ? "You hear only " + root.win.soloName + ". Stop" : root.win.hearing ? "You hear your stream. Stop" : root.telling ? (root.narrow ? root.viewers.lead.replace("Your viewers", "Viewers") : root.viewers.lead) : root.win.healthTitle
            color: root.temporary ? Theme.yellow : Theme.text
        }
        Words {
            id: list
            visible: root.telling
            x: words.x + words.width + 5; anchors.verticalCenter: parent.verticalCenter
            width: Math.max(0, Math.min(implicitWidth, said.width - x)); elide: Text.ElideRight
            text: root.telling ? (root.narrow ? root.viewers.list.replace(" and ", ", ") : root.viewers.list) : ""; weight: 1
        }
        Words {
            id: more
            visible: !root.temporary && !root.narrow && root.win.soundRuns && x + implicitWidth < said.width
            x: (root.telling ? list.x + list.width : words.x + words.width) + 10; anchors.verticalCenter: parent.verticalCenter
            // (0.16.0-beta.16: what a click there does, while something is to be fixed)
            text: root.win.fixes.length ? (root.win.fixes.length === 1 ? "Fix it" : "Show them") : (root.win.health.delay ? root.win.health.delay + " delay" : "")
            color: root.win.fixes.length ? Theme.yellow : Theme.dim
            font.underline: root.win.fixes.length > 0 && saidMouse.containsMouse
        }
        MouseArea { id: saidMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: said.clicked() }
    }
    component Hint: Item {
        id: hint
        property string text: ""
        property string key: ""
        signal clicked()
        width: line.width; height: root.height
        Accessible.role: Accessible.Button
        Accessible.name: text + ", key " + key
        Row { id: line; anchors.verticalCenter: parent.verticalCenter; spacing: 9
            Words { anchors.verticalCenter: parent.verticalCenter; text: hint.text; color: hintMouse.containsMouse ? "#ffffff" : Theme.text2 }
            Key { text: hint.key } }
        MouseArea { id: hintMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: hint.clicked() }
    }
    Row {
        id: right
        anchors.right: parent.right; anchors.rightMargin: root.narrow ? 10 : 18; height: parent.height
        spacing: 20
        readonly property bool mixing: root.win.tab === 0 && !root.narrow
        readonly property var info: root.win.selected !== "" ? root.win.stripInfo(root.win.selected) : ({})
        Hint { visible: right.mixing && root.win.layout === "compact"; text: root.win.panelOpen ? "Close" : "Open " + (right.info.label || ""); key: root.win.panelOpen ? "Esc" : "Enter"; onClicked: root.win.panelOpen = !root.win.panelOpen }
        Hint { visible: !root.narrow; text: "All shortcuts"; key: "F1"; onClicked: root.win.showShortcuts() }
        // (0.16.0-beta.18: here in every window, whichever channel is chosen, in place of the keys M, B and L, which work as before)
        HudButton {
            id: muteMe
            objectName: "mute-me"
            anchors.verticalCenter: parent.verticalCenter; height: 28
            icon: root.win.micMuted ? "mic" : "mic-off"; text: root.win.micMuted ? "Unmute me" : "Mute me"
            checked: root.win.micMuted; tone: root.win.micMuted ? Theme.stream : Theme.text
            onClicked: root.win.setMicMuted(!root.win.micMuted)
            Accessible.name: (root.win.micMuted ? "Unmute me" : "Mute me everywhere") + ", key Ctrl M"
        }
        Row { visible: root.win.layout === "full"; anchors.verticalCenter: parent.verticalCenter; leftPadding: -10; spacing: 4; Key { text: "Ctrl" } Key { text: "M" } }
    }
}
