// SPDX-License-Identifier: GPL-3.0-or-later
// A narrow window (0.16.0-beta.10): the same channels as rows, each with its two sliders lying down, and its mutes.
import QtQuick
import QtQuick.Controls
import Sluice

Flickable {
    id: root
    property var win: null
    contentHeight: list.height
    clip: true
    boundsBehavior: Flickable.StopAtBounds
    ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
    signal opened()
    readonly property bool tiny: width < 340
    Column {
        id: list
        width: root.width
        Repeater {
            model: root.win.channelIds.concat(["output"])
            FocusScope {
                id: row
                required property string modelData
                readonly property var info: { root.win.settings; root.win.appList; return root.win.stripInfo(modelData) }
                readonly property bool chosen: root.win.selected === modelData
                width: list.width; height: 64
                objectName: "strip-" + modelData
                Accessible.role: Accessible.Grouping
                Accessible.name: info.label
                Rectangle { anchors.fill: parent; color: row.chosen ? "#0effffff" : "transparent" }
                TapHandler { onTapped: { root.win.choose(row.modelData); row.forceActiveFocus() } }
                Keys.onReturnPressed: root.opened()
                Icon { x: 12; anchors.verticalCenter: parent.verticalCenter; name: row.info.icon; size: 17; color: Theme.dim }
                Column {
                    x: 40; anchors.verticalCenter: parent.verticalCenter; width: root.tiny ? 66 : 80
                    // (its name opens its panel, as a click on a strip shows it in a wide window)
                    Words { width: parent.width; elide: Text.ElideRight; text: row.info.label; weight: 1
                        font.underline: nameMouse.containsMouse
                        MouseArea { id: nameMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: { root.win.choose(row.modelData); root.opened() } } }
                    Row {
                        LevelNumber { id: youNumber; win: root.win; channel: row.modelData; which: "monitor"; size: 12; muted: row.info.youMuted; caption: row.info.label }
                        Words { text: " · "; size: 12; color: Theme.dim }
                        LevelNumber { id: streamNumber; win: root.win; channel: row.modelData; which: "stream"; size: 12; muted: row.info.streamMuted; caption: row.info.label }
                    }
                }
                Column {
                    id: sliders
                    x: root.tiny ? 112 : 128; anchors.verticalCenter: parent.verticalCenter
                    width: row.width - x - mutes.width - 26
                    Repeater {
                        model: ["monitor", "stream"]
                        Fader {
                            required property string modelData
                            width: sliders.width; upright: false
                            win: root.win; channel: row.modelData; which: modelData
                            caption: row.info.label
                            muted: modelData === "stream" ? row.info.streamMuted : row.info.youMuted
                            live: root.win.liveOf(row.modelData, modelData)
                            onTypeAsked: (modelData === "stream" ? streamNumber : youNumber).type()
                        }
                    }
                }
                MutePair {
                    id: mutes
                    anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
                    width: root.tiny ? 64 : 78
                    win: root.win; channel: row.modelData; caption: row.info.label
                    youMuted: row.info.youMuted; streamMuted: row.info.streamMuted; locked: row.info.locked
                }
                Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
            }
        }
        HudButton { x: 6; flat: true; icon: "plus"; text: "Add channel"; height: 40; onClicked: root.win.addSheet.start() }
    }
}
