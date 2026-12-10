// SPDX-License-Identifier: GPL-3.0-or-later
// A text to read (0.15.0-beta.17): the setup check, what a Help menu action did, or What's new (WhatsNew.qml, which was
// a copy of this until 0.15.0-beta.22).
import QtQuick
import QtQuick.Controls
import Sluice

SluiceDialog {
    id: root
    property string notes: ""
    property int widest: 760
    dialogWidth: Math.min(widest, parent ? parent.width - 80 : widest)
    // (straight in the dialog: it scrolls when the text is long, 0.15.0-beta.19)
    Text {
        width: root.availableWidth
        text: root.notes
        textFormat: Text.MarkdownText
        wrapMode: Text.WordWrap
        color: Theme.text2
        font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        onLinkActivated: function(link) { Qt.openUrlExternally(link) }
    }
    buttons: [HudButton { text: "Close"; tone: Theme.listen; onClicked: root.close() }]
}
