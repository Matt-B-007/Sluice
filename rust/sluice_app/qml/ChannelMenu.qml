// SPDX-License-Identifier: GPL-3.0-or-later
// A channel's ⋯ menu (0.16.0-beta.1): rename, its apps as chips (✕ takes one off), add apps or choose its inputs, music
// lowering (Music), Link, and Remove in red at the bottom.
import QtQuick
import QtQuick.Controls
import Sluice

Popup {
    id: root
    property var channel: null
    property var mixer: null
    property var settings: ({})
    property var appNames: ({})
    signal renameAsked(var channel)
    signal appsAsked(var channel)
    signal inputsAsked(var channel)
    signal removeAsked(var channel)
    signal effectsAsked(var channel)
    width: 272
    padding: 16
    modal: false
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    readonly property bool isInput: !!channel && (channel.devices || []).length > 0
    component Line: Item {
        id: line
        property string text: ""
        property color color: Theme.you
        signal chosen()
        width: 240; height: 28
        activeFocusOnTab: true
        Accessible.role: Accessible.MenuItem
        Accessible.name: text
        Keys.onReturnPressed: chosen()
        Keys.onSpacePressed: chosen()
        Rectangle { anchors.fill: parent; anchors.leftMargin: -6; anchors.rightMargin: -6; radius: 2; color: lineMouse.containsMouse || line.activeFocus ? Theme.fillHi : "transparent" }
        Text { anchors.verticalCenter: parent.verticalCenter; text: line.text; color: line.color; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
        MouseArea { id: lineMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: line.chosen() }
    }
    background: Rectangle { color: Theme.sheet; border.color: Theme.edge; radius: 2 }
    contentItem: Column {
        spacing: 0
        Text { text: root.channel ? (root.channel.label || "").toUpperCase() : ""; color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(11); font.letterSpacing: 2.6; bottomPadding: 10 }
        Line { text: "Rename…"; onChosen: { root.close(); root.renameAsked(root.channel) } }
        Item { width: 1; height: 6 }
        Text { visible: !root.isInput; text: "APPS ON THIS CHANNEL"; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(10); font.letterSpacing: 2 }
        Flow {
            visible: !root.isInput
            width: 240; spacing: 6; topPadding: 6; bottomPadding: 4
            Repeater {
                model: root.channel ? (root.channel.apps || []) : []
                Rectangle {
                    required property string modelData
                    width: chip.implicitWidth + 30; height: 24; radius: 2; color: Theme.fill
                    Text { id: chip; x: 8; anchors.verticalCenter: parent.verticalCenter; text: root.appNames[modelData] || (modelData.indexOf("steam:") === 0 ? "Steam game " + modelData.slice(6) + " (not installed)" : modelData); color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
                    Text {
                        anchors.right: parent.right; anchors.rightMargin: 7; anchors.verticalCenter: parent.verticalCenter
                        text: "✕"; color: xMouse.containsMouse ? Theme.red : Theme.dim; font.pixelSize: Theme.px(10)
                        MouseArea { id: xMouse; anchors.fill: parent; anchors.margins: -4; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.mixer.edit("assign_app", JSON.stringify([parent.parent.modelData, ""])) }
                        Accessible.role: Accessible.Button
                        Accessible.name: "Take " + chip.text + " off this channel"
                    }
                }
            }
            Text { visible: root.channel && (root.channel.apps || []).length === 0; text: root.channel && root.channel.id === "desktop" ? "every app on no other channel" : "none yet"; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
        }
        Line { visible: !root.isInput; text: "+ Add apps…"; onChosen: { root.close(); root.appsAsked(root.channel) } }
        Line { visible: root.isInput || (root.channel && root.channel.id === "desktop"); text: "Inputs…"; onChosen: { root.close(); root.inputsAsked(root.channel) } }
        Line { visible: !!root.channel && (root.channel.effects || []).length > 0 && !root.isInput; text: "Its effects…"; onChosen: { root.close(); root.effectsAsked(root.channel) } }
        Rectangle { width: 240; height: 1; color: Theme.line }
        Item {
            visible: !!root.channel && root.channel.id === "music"
            width: 240; height: 32
            Text { anchors.verticalCenter: parent.verticalCenter; text: "Lower while I talk"; color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
            SluiceSwitch { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; checked: !!root.settings.duck_music; onToggled: root.mixer.choose_setting("duck_music", JSON.stringify(checked)); Accessible.name: "Lower music while I talk" }
        }
        Item {
            width: 240; height: 32
            Text { anchors.verticalCenter: parent.verticalCenter; text: "Link You and Stream"; color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
            SluiceSwitch { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; checked: !!root.channel && !!root.channel.linked; onToggled: root.mixer.set_linked(root.channel.id, checked); Accessible.name: "Link You and Stream" }
        }
        Rectangle { width: 240; height: 1; color: Theme.line }
        Line {
            text: root.channel && root.channel.id === "desktop" ? "Desktop cannot be removed" : "Remove channel…"
            color: root.channel && root.channel.id === "desktop" ? Theme.faint : Theme.red
            enabled: !!root.channel && root.channel.id !== "desktop"
            onChosen: { root.close(); root.removeAsked(root.channel) }
        }
    }
}
