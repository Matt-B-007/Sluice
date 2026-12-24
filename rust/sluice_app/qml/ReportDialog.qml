// SPDX-License-Identifier: GPL-3.0-or-later
// Settings › Help › Report a problem: the whole report, shown before anything is saved, cleaned of your name, computer name, home
// folder and addresses. Save it, or copy it, and send it to the developer (the Discord, or an issue on GitHub).
import QtQuick
import QtQuick.Controls
import Sluice

SluiceDialog {
    id: root
    property var mixer: null
    property string text: ""
    property string saved: ""
    property string extra: ""           // (0.16.0-beta.1) what only the window knows: its size and layout, the voice dials, first run
    title: "Report a problem"
    dialogWidth: Math.min(760, parent ? parent.width - 80 : 760)
    // (0.16.0-beta.2: the window's lines go in before the log; they came after it, at the very end)
    function start() { saved = ""; text = mixer.report_text(extra); open() }
    Text { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); text: "This is everything it holds. Your user name, computer name, home folder and addresses are taken out, and OBS's password is never in it." }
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
            background: Rectangle { color: Theme.well; radius: 8; border.color: "#26272b" }
            Accessible.name: "The report"
        }
    }
    Text { visible: root.saved !== ""; text: root.saved; color: Theme.green; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); width: parent.width; wrapMode: Text.WordWrap }
    buttons: [
        HudButton { text: "Close"; onClicked: root.close() },
        HudButton { text: "Copy"; onClicked: { area.selectAll(); area.copy(); area.deselect(); root.saved = "Copied." } },
        HudButton { text: "Save"; checked: true; onClicked: root.saved = root.mixer.save_report(root.text) }
    ]
}
