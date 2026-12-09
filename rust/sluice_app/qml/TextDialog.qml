// SPDX-License-Identifier: GPL-3.0-or-later
// A text to read (0.15.0-beta.17): the setup check, or what a Help menu action did.
import QtQuick
import QtQuick.Controls
import Sluice

SluiceDialog {
    id: root
    property string notes: ""
    dialogWidth: Math.min(760, parent ? parent.width - 80 : 760)
    ScrollView {
        width: parent.width
        height: 380
        clip: true
        Text {
            width: root.availableWidth - 20
            text: root.notes
            textFormat: Text.MarkdownText
            wrapMode: Text.WordWrap
            color: Theme.text2
            font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
        }
    }
    buttons: [HudButton { text: "Close"; tone: Theme.listen; onClicked: root.close() }]
}
