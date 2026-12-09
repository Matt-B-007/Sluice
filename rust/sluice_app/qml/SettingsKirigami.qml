// SPDX-License-Identifier: GPL-3.0-or-later
// Settings with Kirigami (KDE's libraries), where they are installed; the same choices as SettingsPlain. Loaded at run time
// (not compiled in), so Sluice builds and runs without Kirigami.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import Qt.labs.platform as Platform
import Sluice

Kirigami.ScrollablePage {
    id: root
    property var mixer: null
    property var settings: ({})
    property var update: ({})
    title: "Settings"
    Kirigami.FormLayout {
        Kirigami.Separator { Kirigami.FormData.label: "Appearance"; Kirigami.FormData.isSection: true }
        Controls.ComboBox {
            Kirigami.FormData.label: "Look:"
            model: ["Console", "Clean", "Glass"]
            currentIndex: root.settings.look === "clean" ? ((root.settings.glass || 0) > 0 ? 2 : 1) : 0
            onActivated: function(i) { if (root.mixer) root.mixer.choose_look(i === 0 ? "console" : "clean", i === 2 ? 1 : 0) }
        }
        Controls.ComboBox {
            Kirigami.FormData.label: "Background:"
            model: ["Aurora", "Midnight", "Graphite", "Your picture"]
            currentIndex: Math.max(0, ["aurora", "midnight", "graphite", "picture"].indexOf(root.settings.wallpaper))
            onActivated: function(i) {
                if (i === 3 && !root.settings.wallpaper_picture) pictureDialog.open()
                else if (root.mixer) root.mixer.choose_wallpaper(["aurora", "midnight", "graphite", "picture"][i])
            }
        }
        Controls.Button { text: "Choose a picture…"; onClicked: pictureDialog.open() }
        Platform.FileDialog {
            id: pictureDialog
            title: "Choose a picture"
            fileMode: Platform.FileDialog.OpenFile
            nameFilters: ["Pictures (*.png *.jpg *.jpeg *.webp)"]
            onAccepted: root.mixer.choose_picture(file.toString())
        }
        Controls.ComboBox {
            Kirigami.FormData.label: "Show levels as:"
            model: ["Percent and dB", "Percent", "dB"]
            currentIndex: Math.max(0, ["both", "percent", "db"].indexOf(root.settings.level_units || "both"))
            onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("level_units", JSON.stringify(["both", "percent", "db"][i])) }
        }
        Controls.ComboBox {
            Kirigami.FormData.label: "Accent colour (Console):"
            model: Theme.accentNames.map(function(a) { return a[1] })
            currentIndex: Math.max(0, Theme.accentNames.map(function(a) { return a[0] }).indexOf(root.settings.accent || "plasma"))
            onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("accent", JSON.stringify(Theme.accentNames[i][0])) }
        }
        Controls.ComboBox {
            Kirigami.FormData.label: "Dial readout (Console):"
            model: ["Chosen by each channel's kind", "The same on every dial", "Each channel its own"]
            currentIndex: Math.max(0, ["auto", "all", "each"].indexOf(root.settings.readout_mode || "auto"))
            onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("readout_mode", JSON.stringify(["auto", "all", "each"][i])) }
        }
        Controls.ComboBox {
            Kirigami.FormData.label: "On every dial:"
            visible: (root.settings.readout_mode || "auto") === "all"
            model: Theme.readoutStyles.map(function(r) { return r[0] + "  " + r[1] })
            currentIndex: Math.max(0, "ABCDEFGHIJKLMNOP".indexOf(root.settings.readout_all || "A"))
            onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("readout_all", JSON.stringify(Theme.readoutStyles[i][0])) }
        }
        Repeater {
            model: (root.settings.readout_mode || "auto") === "each" ? (root.settings.channels || []) : []
            Controls.ComboBox {
                required property var modelData
                Kirigami.FormData.label: modelData.label + ":"
                model: Theme.readoutStyles.map(function(r) { return r[0] + "  " + r[1] })
                currentIndex: Math.max(0, "ABCDEFGHIJKLMNOP".indexOf(Theme.styleFor(modelData)))
                onActivated: function(i) {
                    var each = JSON.parse(JSON.stringify(root.settings.readout_each || {}))
                    each[modelData.id] = Theme.readoutStyles[i][0]
                    root.mixer.choose_setting("readout_each", JSON.stringify(each))
                }
            }
        }
        Controls.ComboBox {
            Kirigami.FormData.label: "Smoothness:"
            model: ["Light (15 frames a second)", "Smooth (30 frames a second)", "Max (follows the audio)"]
            currentIndex: Math.max(0, ["light", "smooth", "max"].indexOf(root.settings.smoothness || "smooth"))
            onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("smoothness", JSON.stringify(["light", "smooth", "max"][i])) }
        }
        Kirigami.Separator { Kirigami.FormData.label: "Audio"; Kirigami.FormData.isSection: true }
        Controls.ComboBox {
            Kirigami.FormData.label: "Buffer (delay):"
            model: [256, 512, 1024, 2048].map(function(n) { return n + " frames (about " + Math.round(n / 48) + " ms)" + (n === 512 ? ", the default" : "") })
            currentIndex: Math.max(0, [256, 512, 1024, 2048].indexOf(root.settings.buffer_frames || 512))
            onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("buffer_frames", JSON.stringify([256, 512, 1024, 2048][i])) }
        }
        Kirigami.Separator { Kirigami.FormData.label: "Accessibility"; Kirigami.FormData.isSection: true }
        Controls.Switch {
            Kirigami.FormData.label: "Reduce effects:"
            checked: !!root.settings.reduce_effects
            onToggled: if (root.mixer) root.mixer.choose_setting("reduce_effects", JSON.stringify(checked))
        }
        Controls.ComboBox {
            Kirigami.FormData.label: "Text size:"
            model: ["Normal", "Large", "Larger"]
            currentIndex: Math.max(0, ["normal", "large", "larger"].indexOf(root.settings.text_size))
            onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("text_size", JSON.stringify(["normal", "large", "larger"][i])) }
        }
        Kirigami.Separator { Kirigami.FormData.label: "Updates"; Kirigami.FormData.isSection: true }
        Controls.Switch {
            Kirigami.FormData.label: "Check every day:"
            checked: !!root.settings.check_daily
            onToggled: if (root.mixer) root.mixer.choose_setting("check_daily", JSON.stringify(checked))
        }
        Controls.Switch {
            Kirigami.FormData.label: "Put updates in by themselves:"
            checked: !!root.settings.auto_update
            onToggled: if (root.mixer) root.mixer.choose_setting("auto_update", JSON.stringify(checked))
        }
        Controls.ComboBox {
            Kirigami.FormData.label: "Channel:"
            model: ["Stable", "Beta"]
            currentIndex: root.settings.update_channel === "beta" ? 1 : 0
            onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("update_channel", JSON.stringify(i ? "beta" : "stable")) }
        }
        Controls.Label {
            Kirigami.FormData.label: "Now:"
            text: root.update.message || ("This is Sluice " + (root.mixer ? root.mixer.version : ""))
            wrapMode: Text.WordWrap
        }
        Controls.Button {
            text: root.update.state === "checking" ? "Checking…" : root.update.state === "downloading" ? "Downloading…" : "Check for updates"
            enabled: root.update.state !== "checking" && root.update.state !== "downloading"
            onClicked: root.mixer.check_for_update(false)
        }
        Controls.Button {
            visible: root.update.state === "available" && !!root.update.can_install
            text: "Download Sluice " + (root.update.version || "")
            onClicked: root.mixer.check_for_update(true)
        }
        Controls.Button { visible: root.update.state === "ready"; text: "Restart now"; onClicked: root.mixer.restart() }
        Controls.Button {
            visible: !!root.update.previous
            text: "Go back to " + (root.update.previous || "")
            onClicked: text = root.mixer.go_back()
        }
        Controls.Button {
            Kirigami.FormData.label: "Skip a version:"
            text: root.settings.skipped_version ? "Skipped: " + root.settings.skipped_version : "Skip the version on offer"
            enabled: !!root.update && root.update.state === "available" && root.update.version !== (root.settings.skipped_version || "")
            onClicked: root.mixer.choose_setting("skipped_version", JSON.stringify(root.update.version || ""))
        }
        Kirigami.Separator { Kirigami.FormData.label: "Your settings"; Kirigami.FormData.isSection: true }
        RowLayout {
            Kirigami.FormData.label: "File:"
            Controls.Button { text: "Export…"; onClicked: exportDialog.open() }
            Controls.Button { text: "Import…"; onClicked: importDialog.open() }
        }
        RowLayout {
            Kirigami.FormData.label: "Restore earlier:"
            Controls.ComboBox {
                id: backupList
                property var items: []
                model: items.length ? items.map(function(b) { return b.label }) : ["No earlier versions yet"]
                enabled: items.length > 0
                Component.onCompleted: items = root.mixer ? JSON.parse(root.mixer.backups() || "[]") : []
            }
            Controls.Button {
                text: "Restore"
                enabled: backupList.items.length > 0
                onClicked: fileNote.text = root.mixer.import_settings(backupList.items[backupList.currentIndex].path)
            }
        }
        Controls.Label { id: fileNote; visible: text !== ""; wrapMode: Text.WordWrap }
        Platform.FileDialog {
            id: exportDialog
            title: "Export settings"
            fileMode: Platform.FileDialog.SaveFile
            nameFilters: ["Settings (*.json)"]
            onAccepted: fileNote.text = root.mixer.export_settings(file.toString())
        }
        Platform.FileDialog {
            id: importDialog
            title: "Import settings"
            fileMode: Platform.FileDialog.OpenFile
            nameFilters: ["Settings (*.json)"]
            onAccepted: fileNote.text = root.mixer.import_settings(file.toString())
        }
        Kirigami.Separator { Kirigami.FormData.label: "Closing the window"; Kirigami.FormData.isSection: true }
        Controls.ComboBox {
            Kirigami.FormData.label: "When closed:"
            model: ["Keep running in the tray", "Quit Sluice"]
            currentIndex: root.settings.close_action === "quit" ? 1 : 0
            onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("close_action", JSON.stringify(i ? "quit" : "tray")) }
        }
    }
}
