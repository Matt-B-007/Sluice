// SPDX-License-Identifier: GPL-3.0-or-later
// A dropdown in Sluice's look (0.15.0-beta.20): a rounded field, and a list in
// the window's colours whose long entries wrap. `model` is a list of words, or of [value, words] pairs with textRole "1".
import QtQuick
import QtQuick.Controls
import Sluice

ComboBox {
    id: combo
    implicitHeight: 28
    leftPadding: 12
    rightPadding: 30
    readonly property bool pairs: textRole !== ""
    // which entry the setting has now: kept shown after you choose (Qt's own drops its binding once you pick one, so a
    // setting changed elsewhere, by an import or a controller, was not shown)
    property int selected: -1
    // (-1: no setting behind it, such as a list of backups: the choice is the one you made)
    Binding on currentIndex { when: combo.selected >= 0; value: combo.selected; restoreMode: Binding.RestoreNone }
    function words(i) { var m = model ? model[i] : undefined; return m === undefined ? "" : (pairs ? m[textRole] : String(m)) }
    // (lists of [value, words]: Qt's own text for them came out empty, 0.16.0-beta.1)
    displayText: currentIndex >= 0 ? words(currentIndex) : ""
    background: Rectangle {
        radius: 8
        border.color: combo.visualFocus ? Theme.text : "#050506"
        opacity: combo.enabled ? 1 : 0.5
        gradient: Gradient {
            GradientStop { position: 0; color: combo.hovered || combo.popup.visible ? "#323338" : "#282a2d" }
            GradientStop { position: 1; color: combo.hovered || combo.popup.visible ? "#26272b" : "#1b1c1f" }
        }
    }
    contentItem: Text {
        text: combo.displayText
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        id: chosenWords
    }
    onHoveredChanged: { if (hovered && chosenWords.truncated && !popup.visible) Theme.askTip(combo, displayText); else Theme.dropTip(combo) }   // (0.16.0-beta.13)
    indicator: Icon { x: combo.width - width - 9; y: (combo.height - height) / 2; name: "chevrons-up-down"; size: 14; color: Theme.dim }
    delegate: ItemDelegate {
        required property int index
        width: combo.popup.width - 10
        highlighted: combo.highlightedIndex === index
        contentItem: Text {
            text: combo.words(index)
            wrapMode: Text.Wrap
            color: index === combo.currentIndex ? "#ffffff" : Theme.text
            font.family: index === combo.currentIndex ? Theme.mediumFamily : Theme.textFamily; font.pixelSize: Theme.px(13)
        }
        background: Rectangle { radius: 7; color: parent.highlighted ? Theme.chosen : "transparent" }
    }
    popup: Popup {
        y: combo.height + 4
        width: Math.max(combo.width, 220)
        implicitHeight: Math.min(contentItem.implicitHeight + 10, 360)
        padding: 5
        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: combo.popup.visible ? combo.delegateModel : null
            currentIndex: combo.highlightedIndex
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator {}
        }
        background: Rectangle {
            radius: 11
            color: Theme.sheet
            border.color: Theme.edge
        }
    }
}
