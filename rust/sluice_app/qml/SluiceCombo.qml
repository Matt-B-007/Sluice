// SPDX-License-Identifier: GPL-3.0-or-later
// A dropdown in Sluice's look (0.15.0-beta.20; Qt's own was a plain grey box): a rounded field with an arrow, and a list in
// the window's colours whose long entries wrap. `model` is a list of words, or of [value, words] pairs with textRole "1".
import QtQuick
import QtQuick.Controls
import Sluice

ComboBox {
    id: combo
    implicitHeight: 32
    leftPadding: 12
    rightPadding: 30
    readonly property bool pairs: textRole !== ""
    // which entry the setting has now: kept shown after you choose (Qt's own drops its binding once you pick one, so a
    // setting changed elsewhere, by an import or a controller, was not shown)
    property int selected: -1
    // (-1: no setting behind it, such as a list of backups: the choice is the one you made)
    Binding on currentIndex { when: combo.selected >= 0; value: combo.selected; restoreMode: Binding.RestoreNone }
    function words(i) { var m = model[i]; return m === undefined ? "" : (pairs ? m[textRole] : String(m)) }
    background: Rectangle {
        radius: Theme.clean ? 9 : 0
        color: combo.down || combo.popup.visible ? Qt.rgba(1, 1, 1, 0.12) : combo.hovered ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(1, 1, 1, 0.06)
        border.color: combo.activeFocus ? Theme.accent : (Theme.clean ? Theme.edgeHi : Theme.edge)
        opacity: combo.enabled ? 1 : 0.5
    }
    contentItem: Text {
        text: combo.displayText
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
        color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
    }
    indicator: Text {
        x: combo.width - width - 12; y: (combo.height - height) / 2
        text: "▾"; color: Theme.dim; font.pixelSize: 14
    }
    delegate: ItemDelegate {
        required property int index
        width: combo.popup.width - 8
        highlighted: combo.highlightedIndex === index
        contentItem: Text {
            text: combo.words(index)
            wrapMode: Text.Wrap
            color: index === combo.currentIndex ? Theme.listenText : Theme.text
            font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
            font.weight: index === combo.currentIndex ? Font.DemiBold : Font.Normal
        }
        background: Rectangle { radius: Theme.clean ? 6 : 0; color: parent.highlighted ? Qt.rgba(1, 1, 1, 0.1) : "transparent" }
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
            radius: Theme.clean ? 10 : 0
            color: Theme.clean ? "#2a2d35" : "#0e1218"
            border.color: Theme.clean ? Theme.edgeHi : Theme.accent
        }
    }
}
