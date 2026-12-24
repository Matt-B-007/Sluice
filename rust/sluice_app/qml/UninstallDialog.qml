// SPDX-License-Identifier: GPL-3.0-or-later
// Settings › Backup and reset › Remove Sluice (0.15.0-beta.17): the list of what goes first, then Sluice
// closes and the command-line program removes it (sluice --uninstall --yes), checking that nothing is left.
import QtQuick
import Sluice

SluiceDialog {
    id: root
    property var mixer: null
    property string plan: ""
    title: "Remove Sluice"
    dialogWidth: Math.min(760, parent ? parent.width - 80 : 760)

    function start() { refresh(); open() }
    function listText(plan) {
        var gone = [], kept = []
        plan.split("\n").forEach(function(l) {
            var m = /^\s+- (.*?)  \((.*)\)$/.exec(l)
            if (m) { gone.push("- **" + m[2].charAt(0).toUpperCase() + m[2].slice(1) + "**: `" + m[1] + "`"); return }
            var k = /^Left alone: (.*?): (.*)$/.exec(l)
            if (k) kept.push("- `" + k[1] + "`: " + k[2])
        })
        // (no list at all: the command line could not make one, and what it said is shown as it is)
        if (plan.indexOf("Sluice will remove:") < 0) return plan.trim() || "The list of what to remove could not be made."
        return (gone.length ? gone.join("\n") : "Nothing of Sluice is installed here.") + (kept.length ? "\n\n**Left alone**\n\n" + kept.join("\n") : "")
    }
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
            // (0.16.0-beta.2) the demo shows what would go but never uninstalls
            text: root.mixer && root.mixer.demo ? "This is the demo: it shows what would be removed, but uninstalls nothing. Start Sluice without --demo to uninstall it."
                : "Sluice closes, your speakers and mic go back to how they were, and what is listed below goes. It checks that nothing is left. System packages such as PipeWire and Qt stay."
        }
        SluiceCheck {
            id: keep
            text: "Keep my settings, styles and logs"
            onToggled: root.refresh()
        }
        // what goes, one to a line: what it is, then where (0.15.0-beta.29: the command's text, broken in the middle of
        // words at the dialog's edge)
        Text {
            width: root.availableWidth
            textFormat: Text.MarkdownText
            text: root.listText(root.plan)
            wrapMode: Text.WrapAtWordBoundaryOrAnywhere
            color: Theme.text2
            font.family: Theme.textFamily
            font.pixelSize: Theme.px(12)
        }
    }
    buttons: [
        HudButton { text: "Cancel"; onClicked: root.close() },
        HudButton { text: "Remove Sluice"; tone: Theme.stream; enabled: !(root.mixer && root.mixer.demo)
                    onClicked: { root.close(); root.mixer.uninstall_after_quit(keep.checked) } }
    ]
}
