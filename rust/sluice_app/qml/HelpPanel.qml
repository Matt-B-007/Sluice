// SPDX-License-Identifier: GPL-3.0-or-later
// Help (the ? button). 0.15.0-beta.24: help only. Set up your apps has its own button at the top of the window, and Hear
// my stream and the mutes are in On Air. 0.15.0-beta.19: what used to be a long plain menu of some twenty-five items, now a panel in Sluice's
// look with four groups. The settings that were in that menu (starting at log-in, the applications menu, desktop widgets,
// the window, folders, resetting, controllers and uninstalling) are in Settings › Sluice and your desktop and › Your
// settings. Each row says what it does; choosing one closes the panel and `chosen` says which.
import QtQuick
import Sluice

SluiceDialog {
    id: root
    property bool hearing: false
    signal chosen(string what)
    title: "Help"
    dialogWidth: Math.min(620, (parent ? parent.width : 620) - 40)

    readonly property var groups: [
        ["Get going", [
            ["tour", "The first-run tour", "A quick look at what everything does"],
            ["shortcuts", "Keyboard shortcuts", "Every key Sluice answers to (F1)"],
            ["whatsnew", "What's new", "The changes in this version"]]],
        ["Something wrong?", [
            ["check", "Check my setup", "PipeWire, devices and what Sluice needs"],
            ["glitch", "I heard a glitch", "Puts a mark in the log (Ctrl+Shift+G)"],
            ["refresh", "Look at devices and apps again", "After plugging something in"],
            ["report", "Report a problem", "A bug report without your private details"]]],
        ["Sluice", [
            ["about", "About Sluice", "Version, licence and credits"],
            ["project", "Project page", "github.com/Matt-B-007/Sluice"],
            ["discord", "Join the Discord", "Ask, suggest, share"]]]]

    function choose(what) { close(); chosen(what) }

    Grid {
        id: grid
        columns: root.availableWidth >= 520 ? 2 : 1
        columnSpacing: 18
        rowSpacing: 14
        width: root.availableWidth
        Repeater {
            model: root.groups
            Column {
                required property var modelData
                width: (grid.width - (grid.columns - 1) * grid.columnSpacing) / grid.columns
                spacing: 2
                Text {
                    text: Theme.cased(modelData[0]); color: Theme.dim; bottomPadding: 4
                    font.family: Theme.clean ? Theme.textFamily : Theme.monoFamily; font.pixelSize: Theme.px(Theme.clean ? 12 : 10)
                    font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 2
                }
                Repeater {
                    model: modelData[1]
                    Rectangle {
                        id: row
                        required property var modelData
                        width: parent.width; height: Math.max(44, words.implicitHeight + 12)
                        radius: Theme.clean ? 10 : 0
                        color: mouse.containsMouse || row.activeFocus ? (Theme.clean ? Qt.rgba(1, 1, 1, 0.07) : Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.12)) : "transparent"
                        border.color: row.activeFocus ? Theme.accent : "transparent"
                        activeFocusOnTab: true
                        Keys.onReturnPressed: root.choose(modelData[0])
                        Keys.onSpacePressed: root.choose(modelData[0])
                        Accessible.role: Accessible.Button
                        Accessible.name: modelData[1]
                        Accessible.description: modelData[2]
                        Column {
                            id: words
                            anchors.left: parent.left; anchors.leftMargin: 10
                            anchors.right: parent.right; anchors.rightMargin: 10
                            anchors.verticalCenter: parent.verticalCenter
                            Text { width: parent.width; text: row.modelData[1]; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(14); elide: Text.ElideRight }
                            Text { width: parent.width; text: row.modelData[2]; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); elide: Text.ElideRight }
                        }
                        MouseArea { id: mouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.choose(row.modelData[0]) }
                    }
                }
            }
        }
    }
}
