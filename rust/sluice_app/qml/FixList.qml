// SPDX-License-Identifier: GPL-3.0-or-later
// What needs fixing now (0.16.0-beta.16): opens over the line at the bottom, from that line and from Settings › Sound. Each thing has
// what is wrong, what it does, and the button that puts it right. A thing goes by itself once it is right again.
import QtQuick
import QtQuick.Controls
import Sluice

Popup {
    id: root
    property var win: null
    width: Math.min(460, parent ? parent.width - 20 : 460)
    height: Math.min(list.height + 30, parent ? parent.height - 70 : 400)
    padding: 0
    modal: false
    focus: true
    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
    background: Rectangle { color: Theme.sheet; border.color: Theme.edge; radius: 13 }
    contentItem: Flickable {
        contentHeight: list.height + 28
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
        Column {
            id: list
            x: 18; y: 16; width: parent.width - 36
            Words { width: parent.width; bottomPadding: 6; text: root.win && root.win.fixes.length === 1 ? "1 thing to fix" : (root.win ? root.win.fixes.length : 0) + " things to fix"; size: 12; weight: 1; color: Theme.dim }
            Repeater {
                model: root.win ? root.win.fixes : []
                Item {
                    id: one
                    required property var modelData
                    required property int index
                    width: list.width; height: said.height + buttons.height + (index === root.win.fixes.length - 1 ? 24 : 34)
                    Rectangle { visible: one.index > 0; width: parent.width; height: 1; color: Theme.line }
                    Icon { y: 13; name: "triangle-alert"; size: 16; color: Theme.yellow }
                    Column {
                        id: said
                        x: 28; y: 11; width: parent.width - x
                        Words { width: parent.width; wrapMode: Text.WordWrap; text: one.modelData.title }
                        Words { visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; topPadding: 2; text: one.modelData.detail; size: 12; color: Theme.dim }
                    }
                    Row {
                        id: buttons
                        x: 28; y: said.y + said.height + 10; spacing: 8
                        HudButton { height: Theme.px(28); checked: true; text: one.modelData.button; onClicked: { root.close(); root.win.fix(one.modelData) } }
                        // (only what may be meant so)
                        HudButton { visible: !!one.modelData.leave; flat: true; height: Theme.px(28); text: "Leave it"; onClicked: root.win.leaveFix(one.modelData) }
                    }
                }
            }
        }
    }
}
