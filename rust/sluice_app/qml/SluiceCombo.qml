// SPDX-License-Identifier: GPL-3.0-or-later
// A dropdown in Sluice's look (0.15.0-beta.20; Qt's own was a plain grey box): a rounded field with an arrow, and a list in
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
        radius: 2
        color: combo.down || combo.popup.visible ? "#2ad4eef6" : combo.hovered ? Theme.fillHi : Theme.fill
        border.color: combo.visualFocus ? Theme.you : "transparent"
        opacity: combo.enabled ? 1 : 0.5
    }
    contentItem: Text {
        text: combo.displayText
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
    }
    indicator: Text {
        x: combo.width - width - 12; y: (combo.height - height) / 2
        text: "⌄"; color: Theme.dim; font.pixelSize: 13
    }
    delegate: ItemDelegate {
        required property int index
        width: combo.popup.width - 8
        highlighted: combo.highlightedIndex === index
        contentItem: Text {
            text: combo.words(index)
            wrapMode: Text.Wrap
            color: index === combo.currentIndex ? Theme.listenText : Theme.text
            font.family: index === combo.currentIndex ? Theme.mediumFamily : Theme.textFamily; font.pixelSize: Theme.px(12)
        }
        background: Rectangle { radius: 2; color: parent.highlighted ? Theme.fillHi : "transparent" }
    }
    popup: Popup {
        y: combo.height + 4
        width: Math.max(combo.width, 220)
        implicitHeight: Math.min(contentItem.implicitHeight + 8, 360)
        padding: 4
        contentItem: ListView {
            clip: true
            implicitHeight: contentHeight
            model: combo.popup.visible ? combo.delegateModel : null
            currentIndex: combo.highlightedIndex
            boundsBehavior: Flickable.StopAtBounds
            ScrollIndicator.vertical: ScrollIndicator {}
        }
        background: Rectangle {
            radius: 2
            color: Theme.sheet
            border.color: Theme.edge
        }
    }
}
