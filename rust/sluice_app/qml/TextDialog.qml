// SPDX-License-Identifier: GPL-3.0-or-later
// A text to read (0.15.0-beta.17): the setup check, what a Help menu action did, or What's new (WhatsNew.qml, which was
// a copy of this until 0.15.0-beta.22).
import QtQuick
import QtQuick.Controls
import Sluice

SluiceDialog {
    id: root
    property string notes: ""
    // (0.16.0-beta.3) a message (say()) is shown as it is, not read as Markdown: a name or an error with "<" or "*" in it
    // could vanish or turn bold, as What's new did
    property bool plain: false
    property int widest: 760
    dialogWidth: Math.min(widest, parent ? parent.width - 80 : widest)
    // (straight in the dialog: it scrolls when the text is long, 0.15.0-beta.19)
    // (a TextEdit that cannot be edited, so a command can be selected and copied: 0.15.0-beta.29)
    TextEdit {
        width: root.availableWidth
        readOnly: true
        selectionColor: Theme.listen
        text: root.notes
        textFormat: root.plain ? Text.PlainText : Text.MarkdownText
        // (a long command or path breaks anywhere rather than running past the edge: 0.15.0-beta.29)
        wrapMode: Text.WrapAtWordBoundaryOrAnywhere
        selectByMouse: true
        color: Theme.text2
        font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        onLinkActivated: function(link) { Qt.openUrlExternally(link) }
    }
    buttons: [HudButton { text: "Close"; tone: Theme.listen; onClicked: root.close() }]
}
