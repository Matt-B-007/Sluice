// SPDX-License-Identifier: GPL-3.0-or-later
// A channel's ⋯ menu (0.16.0-beta.10): rename, its apps, its inputs, its effects, whether You and Stream move together, whether it
// is lowered while you talk (music), and Remove, in coral, at the bottom.
import QtQuick
import QtQuick.Controls
import Sluice

Popup {
    id: root
    property var win: null
    property var asked: null                 // the channel it was opened for
    // (0.16.0-beta.12: as it is now. It was the one from when the menu opened, so Move together, pressed twice, stayed on)
    readonly property var channel: asked && win.channels.find(function(c) { return c.id === asked.id }) || null
    readonly property bool isMic: !!channel && win.micChannel !== null && channel.id === win.micChannel.id
    readonly property bool isDesktop: !!channel && channel.id === "desktop"
    // (as the engine lowers: the Music channel, or one with "music" in its name)
    readonly property bool isMusic: !!channel && (channel.id === "music" || (channel.label || "").toLowerCase().indexOf("music") >= 0)
    function done(what) { var c = channel; close(); what(c) }
    width: 290
    padding: 7
    modal: false
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    component Line: PanelLine { x: 12; width: root.availableWidth - 24; height: Theme.px(36) }
    component Rule: Item { width: root.availableWidth; height: 13; Rectangle { y: 6; width: parent.width; height: 1; color: "#14ffffff" } }
    background: Rectangle { color: Theme.sheet; border.color: Theme.edge; radius: 13 }
    contentItem: Column {
        spacing: 0
        Line { icon: "pencil"; text: "Rename"; onClicked: root.done(function(c) { root.win.dialogs.openRename(c) }) }
        Line { visible: !root.isMic && !root.isDesktop; icon: "plus"; text: "Add an app"; tail: root.channel ? root.win.countWords((root.channel.apps || []).length, "app") : ""; onClicked: root.done(function(c) { root.win.dialogs.openApps(c) }) }
        Line { icon: "mic"; text: "Microphones and inputs"; tail: root.channel ? String((root.channel.devices || []).length || "None") : ""; onClicked: root.done(function(c) { root.win.dialogs.openInputs(c) }) }
        Line { icon: "sliders-horizontal"; text: root.isMic ? "Fine-tune my voice" : "Its effects"; tail: root.channel && !root.isMic ? String((root.channel.effects || []).filter(function(e) { return !e.bypass }).length || "None") : ""; onClicked: root.done(function(c) { root.win.toggleTuning(c) }) }
        Rule {}
        Line { icon: "link"; text: "Move together"; onClicked: root.win.mixer.set_linked(root.channel.id, !root.channel.linked)
            SluiceSwitch { checked: !!root.channel && !!root.channel.linked; onToggled: root.win.mixer.set_linked(root.channel.id, checked); Accessible.name: "Move You and Stream together" } }
        Line { visible: root.isMusic; icon: "volume-1"; text: "Lower while I talk"; onClicked: root.win.mixer.choose_setting("duck_music", JSON.stringify(!root.win.settings.duck_music))
            SluiceSwitch { checked: !!root.win.settings.duck_music; onToggled: root.win.mixer.choose_setting("duck_music", JSON.stringify(checked)); Accessible.name: "Lower music while I talk" } }
        Rule {}
        Line { icon: "trash-2"; text: root.isDesktop ? "Desktop cannot be removed" : "Remove channel"; color: root.isDesktop ? Theme.faint : Theme.streamText; enabled: !root.isDesktop; onClicked: root.done(function(c) { root.win.dialogs.openRemove(c) }) }
    }
}
