// SPDX-License-Identifier: GPL-3.0-or-later
// Help › Report a problem: the whole report, shown before anything is saved, cleaned of your name, computer name, home
// folder and addresses. Save it, or copy it, and send it to the developer (the Discord, or an issue on GitHub).
import QtQuick
import QtQuick.Controls
import Sluice

SluiceDialog {
    id: root
    property var mixer: null
    property string text: ""
    property string saved: ""
    title: "Report a problem"
    dialogWidth: Math.min(760, parent ? parent.width - 80 : 760)
    function start() { saved = ""; text = mixer.report_text(); open() }
    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); text: "This is everything the report holds. Your user name, computer name, home folder and addresses are already taken out. OBS's password is never in it." }
    ScrollView {
        width: parent.width; height: Math.min(area.implicitHeight + 4, Math.max(160, root.height - 260))
        clip: true
        TextArea {
            id: area
            text: root.text
            readOnly: true
            selectByMouse: true
            wrapMode: TextEdit.NoWrap
            font.family: Theme.monoFamily; font.pixelSize: Theme.px(11)
            color: Theme.text2
            background: Rectangle { color: Theme.clean ? "#1c1e24" : "#080a0e" }
            Accessible.name: "The report"
        }
    }
    Text { visible: root.saved !== ""; text: root.saved; color: Theme.live; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); width: parent.width; wrapMode: Text.WordWrap }
    buttons: [
        HudButton { text: "Close"; onClicked: root.close() },
        HudButton { text: "Copy"; onClicked: { area.selectAll(); area.copy(); area.deselect(); root.saved = "Copied." } },
        HudButton { text: "Save"; tone: Theme.listen; onClicked: root.saved = root.mixer.save_report(root.text) }
    ]
}
