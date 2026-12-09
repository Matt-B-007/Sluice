// SPDX-License-Identifier: GPL-3.0-or-later
// Help › Uninstall Sluice (0.15.0-beta.17; ui_uninstall in the Python window): the list of what goes first, then Sluice
// closes and the command-line program removes it (sluice --uninstall --yes), checking that nothing is left.
import QtQuick
import QtQuick.Controls as Controls
import Sluice

SluiceDialog {
    id: root
    property var mixer: null
    property string plan: ""
    title: "Uninstall Sluice"
    dialogWidth: Math.min(760, parent ? parent.width - 80 : 760)

    function start() { refresh(); open() }
    function refresh() {
        var args = ["--uninstall", "--dry-run"]
        if (keep.checked) args.push("--keep-settings")
        plan = mixer ? mixer.cli(JSON.stringify(args)) : ""
    }

    Column {
        width: parent.width
        spacing: 10
        Text {
            width: parent.width
            wrapMode: Text.WordWrap
            color: Theme.text
            font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
            text: "Sluice closes, then removes what is listed below and checks that nothing is left. System packages such as PipeWire and Qt stay."
        }
        Controls.CheckBox {
            id: keep
            text: "Keep my settings, presets, controller bindings and logs"
            onToggled: root.refresh()
        }
        Controls.ScrollView {
            width: parent.width
            height: 260
            clip: true
            Text {
                width: root.availableWidth - 20
                text: root.plan.replace("(dry run) nothing was removed.", "")
                wrapMode: Text.WrapAnywhere
                color: Theme.text2
                font.family: Theme.monoFamily
                font.pixelSize: Theme.px(12)
            }
        }
    }
    buttons: [
        HudButton { text: "Cancel"; onClicked: root.close() },
        HudButton { text: "Close Sluice and uninstall"; tone: Theme.mute
                    onClicked: { root.close(); root.mixer.uninstall_after_quit(keep.checked) } }
    ]
}
