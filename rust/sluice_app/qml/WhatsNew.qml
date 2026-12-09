// SPDX-License-Identifier: GPL-3.0-or-later
// What's new in this version, once after an update (whatsnew in the Python window), from the changelog Sluice carries.
import QtQuick
import QtQuick.Controls
import Sluice

SluiceDialog {
    id: root
    property var mixer: null
    property string notes: ""
    title: "What's new"
    dialogWidth: Math.min(640, parent ? parent.width - 80 : 640)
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
            onLinkActivated: function(link) { Qt.openUrlExternally(link) }
        }
    }
    buttons: [HudButton { text: "Close"; tone: Theme.listen; onClicked: root.close() }]
    onClosed: if (mixer) mixer.edit("set_notified_version", JSON.stringify([mixer.version]))
}
