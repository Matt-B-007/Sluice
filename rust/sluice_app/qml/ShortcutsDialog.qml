// SPDX-License-Identifier: GPL-3.0-or-later
// The keyboard shortcuts (F1; 0.16.0-beta.10: drawn as keys, it was a table of words).
import QtQuick
import Sluice

SluiceDialog {
    id: root
    title: "Keyboard shortcuts"
    dialogWidth: 520
    component Lines: Column {
        id: lines
        property var list: []
        width: parent.width
        Repeater {
            model: lines.list
            Item {
                id: line
                required property var modelData
                width: lines.width; height: Theme.px(31)
                Words { anchors.verticalCenter: parent.verticalCenter; width: parent.width - keys.width - 10; elide: Text.ElideRight; text: line.modelData[0] }
                Row { id: keys; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                    Repeater { model: line.modelData[1].split(" "); Key { required property string modelData; text: modelData } } }
            }
        }
    }
    component Head: Words { topPadding: 8; size: 12; weight: 1; color: Theme.dim }
    Lines { list: [["Search and do things", "Ctrl K"], ["Mute me everywhere", "Ctrl M"], ["Hear my stream", "Ctrl H"], ["Get ready, or On air", "Ctrl Shift O"], ["Settings", "Ctrl ,"], ["I heard a glitch", "Ctrl Shift G"], ["Full screen", "F11"], ["Quit", "Ctrl Q"]] }
    Head { text: "The chosen channel" }
    Lines { list: [["Mute for you", "M"], ["Mute on stream", "B"], ["Move together, or apart", "L"], ["The next one", "Tab"]] }
    Head { text: "A slider" }
    Words { width: parent.width; wrapMode: Text.WordWrap; color: Theme.text2; text: "Drag it, or use the mouse wheel or the arrow keys: 1% a step, with Shift 5%. Double-click it to go back to 100%. Double-click its number to type a level (80, or -6 dB)." }
    Head { text: "From anywhere, also in a game" }
    Lines { list: [["Mute me everywhere", "Meta Shift M"], ["Get ready, or On air", "Meta Shift O"]] }
    Words { width: parent.width; wrapMode: Text.WordWrap; size: 12; color: Theme.dim; text: "These are your desktop's. In KDE: System Settings, Keyboard, Shortcuts, Sluice." }
    buttons: [HudButton { text: "Close"; checked: true; onClicked: root.close() }]
}
