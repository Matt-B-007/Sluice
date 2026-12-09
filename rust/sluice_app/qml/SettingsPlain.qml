// SPDX-License-Identifier: GPL-3.0-or-later
// Settings with Qt Quick Controls: used where Kirigami is not installed (the one-command and zip installs on a desktop
// without KDE's libraries), and the same choices as the Kirigami version.
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Qt.labs.platform as Platform
import Sluice

Item {
    id: root
    property var mixer: null
    property var settings: ({})
    property var update: ({})
    readonly property var bufferChoices: [256, 512, 1024, 2048]
    readonly property string home: Platform.StandardPaths.writableLocation(Platform.StandardPaths.HomeLocation).toString().replace("file://", "")
    implicitWidth: 640
    implicitHeight: 560

    component Heading: Label { font.family: Theme.textFamily; font.pixelSize: Theme.px(15); font.weight: Font.DemiBold; color: Theme.text; topPadding: 12 }
    component Note: Label { font.family: Theme.textFamily; font.pixelSize: Theme.px(12); color: Theme.dim; wrapMode: Text.WordWrap; Layout.fillWidth: true }

    Rectangle { anchors.fill: parent; color: Theme.clean ? "#1c1e24" : "#0b0e13" }
    Flickable {
        anchors.fill: parent
        anchors.margins: 22
        contentHeight: column.implicitHeight
        clip: true
        ColumnLayout {
            id: column
            width: parent.width
            spacing: 8
            Heading { text: "Appearance" }
            Note { text: "Console: cut corners, capitals and glowing dials. Clean: rounded and calm. Glass: Clean over a rendered background." }
            RowLayout {
                spacing: 8
                Repeater {
                    model: [["console", 0, "Console"], ["clean", 0, "Clean"], ["clean", 1, "Glass"]]
                    RadioButton {
                        required property var modelData
                        text: modelData[2]
                        checked: root.settings.look === modelData[0] && ((root.settings.glass || 0) > 0) === (modelData[1] > 0)
                        onClicked: if (root.mixer) root.mixer.choose_look(modelData[0], modelData[1])
                        Accessible.name: "Look: " + modelData[2]
                    }
                }
            }
            Label { text: "Background (Glass)"; color: Theme.text2; font.family: Theme.textFamily }
            RowLayout {
                spacing: 8
                ComboBox {
                    Layout.preferredWidth: 340
                    model: ["Aurora", "Midnight", "Graphite", "Your picture"]
                    currentIndex: Math.max(0, ["aurora", "midnight", "graphite", "picture"].indexOf(root.settings.wallpaper))
                    onActivated: function(i) {
                        if (i === 3 && !root.settings.wallpaper_picture) pictureDialog.open()
                        else if (root.mixer) root.mixer.choose_wallpaper(["aurora", "midnight", "graphite", "picture"][i])
                    }
                    Accessible.name: "Background"
                }
                Button { text: "Choose a picture…"; onClicked: pictureDialog.open() }
            }
            Platform.FileDialog {
                id: pictureDialog
                title: "Choose a picture"
                fileMode: Platform.FileDialog.OpenFile
                nameFilters: ["Pictures (*.png *.jpg *.jpeg *.webp)"]
                onAccepted: { var why = root.mixer.choose_picture(file.toString()); if (why) fileNote.text = why }
            }
            Label { text: "Show levels as"; color: Theme.text2; font.family: Theme.textFamily }
            ComboBox {
                Layout.preferredWidth: 340
                model: ["Percent and dB", "Percent", "dB"]
                currentIndex: Math.max(0, ["both", "percent", "db"].indexOf(root.settings.level_units || "both"))
                onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("level_units", JSON.stringify(["both", "percent", "db"][i])) }
                Accessible.name: "Show levels as"
            }
            Label { text: "Accent colour (Console)"; color: Theme.text2; font.family: Theme.textFamily }
            ComboBox {
                Layout.preferredWidth: 340
                model: Theme.accentNames.map(function(a) { return a[1] })
                currentIndex: Math.max(0, Theme.accentNames.map(function(a) { return a[0] }).indexOf(root.settings.accent || "plasma"))
                onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("accent", JSON.stringify(Theme.accentNames[i][0])) }
                Accessible.name: "Accent colour"
            }
            Label { text: "Dial readout (Console)"; color: Theme.text2; font.family: Theme.textFamily }
            ComboBox {
                id: readoutMode
                Layout.preferredWidth: 340
                model: ["Chosen by each channel's kind", "The same on every dial", "Each channel its own"]
                currentIndex: Math.max(0, ["auto", "all", "each"].indexOf(root.settings.readout_mode || "auto"))
                onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("readout_mode", JSON.stringify(["auto", "all", "each"][i])) }
                Accessible.name: "Dial readout"
            }
            ComboBox {
                visible: (root.settings.readout_mode || "auto") === "all"
                Layout.preferredWidth: 340
                model: Theme.readoutStyles.map(function(r) { return r[0] + "  " + r[1] })
                currentIndex: Math.max(0, "ABCDEFGHIJKLMNOP".indexOf(root.settings.readout_all || "A"))
                onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("readout_all", JSON.stringify(Theme.readoutStyles[i][0])) }
                Accessible.name: "Readout on every dial"
            }
            Repeater {
                model: (root.settings.readout_mode || "auto") === "each" ? (root.settings.channels || []) : []
                RowLayout {
                    required property var modelData
                    spacing: 8
                    Label { text: modelData.label; color: Theme.text2; font.family: Theme.textFamily; Layout.preferredWidth: 120 }
                    ComboBox {
                        Layout.preferredWidth: 212
                        model: Theme.readoutStyles.map(function(r) { return r[0] + "  " + r[1] })
                        currentIndex: Math.max(0, "ABCDEFGHIJKLMNOP".indexOf(Theme.styleFor(modelData)))
                        onActivated: function(i) {
                            var each = JSON.parse(JSON.stringify(root.settings.readout_each || {}))
                            each[modelData.id] = Theme.readoutStyles[i][0]
                            root.mixer.choose_setting("readout_each", JSON.stringify(each))
                        }
                        Accessible.name: "Readout for " + modelData.label
                    }
                }
            }
            Note {
                text: (root.settings.readout_mode || "auto") === "all"
                    ? Theme.readoutStyles[Math.max(0, "ABCDEFGHIJKLMNOP".indexOf(root.settings.readout_all || "A"))][2]
                    : (root.settings.readout_mode || "auto") === "auto"
                    ? "A heartbeat for voices, warp rings for games, a spectrum for music, pulse bars for everything else."
                    : "Choose a style for each channel's dials."
            }
            Label { text: "Smoothness"; color: Theme.text2; font.family: Theme.textFamily }
            ComboBox {
                Layout.preferredWidth: 340
                model: ["Light (15 frames a second)", "Smooth (30 frames a second)", "Max (follows the audio)"]
                currentIndex: Math.max(0, ["light", "smooth", "max"].indexOf(root.settings.smoothness || "smooth"))
                onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("smoothness", JSON.stringify(["light", "smooth", "max"][i])) }
                Accessible.name: "Smoothness"
            }
            Note { text: "How often the dials and meters redraw. Light uses the least power; Reduce effects always uses Light." }
            Heading { text: "Audio" }
            Label { text: "Buffer (delay)"; color: Theme.text2; font.family: Theme.textFamily }
            ComboBox {
                Layout.preferredWidth: 340
                model: root.bufferChoices.map(function(n) { return n + " frames (about " + Math.round(n / 48) + " ms)" + (n === 512 ? ", the default" : "") })
                currentIndex: Math.max(0, root.bufferChoices.indexOf(root.settings.buffer_frames || 512))
                onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("buffer_frames", JSON.stringify(root.bufferChoices[i])) }
                Accessible.name: "Buffer"
            }
            Note { text: "PipeWire's buffer while Sluice runs, for every program; it changes at once. A larger one is lighter on the computer and stops crackles, with a little more delay. Yours goes back when Sluice quits." }
            Heading { text: "Accessibility" }
            Switch {
                text: "Reduce effects (no glows or moving rings)"
                checked: !!root.settings.reduce_effects
                onToggled: if (root.mixer) root.mixer.choose_setting("reduce_effects", JSON.stringify(checked))
            }
            Label { text: "Text size"; color: Theme.text2; font.family: Theme.textFamily }
            ComboBox {
                Layout.preferredWidth: 340
                model: ["Normal", "Large", "Larger"]
                currentIndex: Math.max(0, ["normal", "large", "larger"].indexOf(root.settings.text_size))
                onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("text_size", JSON.stringify(["normal", "large", "larger"][i])) }
                Accessible.name: "Text size"
            }
            Heading { text: "Updates" }
            Switch {
                text: "Check for updates every day"
                checked: !!root.settings.check_daily
                onToggled: if (root.mixer) root.mixer.choose_setting("check_daily", JSON.stringify(checked))
            }
            Switch {
                text: "Put updates in by themselves"
                checked: !!root.settings.auto_update
                onToggled: if (root.mixer) root.mixer.choose_setting("auto_update", JSON.stringify(checked))
            }
            Label { text: "Channel"; color: Theme.text2; font.family: Theme.textFamily }
            ComboBox {
                Layout.preferredWidth: 340
                model: ["Stable", "Beta"]
                currentIndex: root.settings.update_channel === "beta" ? 1 : 0
                onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("update_channel", JSON.stringify(i ? "beta" : "stable")) }
                Accessible.name: "Update channel"
            }
            Note { text: root.update.message || ("This is Sluice " + (root.mixer ? root.mixer.version : "")) }
            RowLayout {
                spacing: 8
                Button {
                    text: root.update.state === "checking" ? "Checking…" : root.update.state === "downloading" ? "Downloading…" : "Check for updates"
                    enabled: root.update.state !== "checking" && root.update.state !== "downloading"
                    onClicked: root.mixer.check_for_update(false)
                }
                Button {
                    visible: root.update.state === "available" && !!root.update.can_install
                    text: "Download Sluice " + (root.update.version || "")
                    onClicked: root.mixer.check_for_update(true)
                }
                Button { visible: root.update.state === "ready"; text: "Restart now"; onClicked: root.mixer.restart() }
                Button {
                    visible: root.update.state === "available" && root.update.version !== (root.settings.skipped_version || "")
                    text: "Skip this version"
                    onClicked: root.mixer.choose_setting("skipped_version", JSON.stringify(root.update.version || ""))
                }
                Button {
                    visible: !!root.update.previous
                    text: "Go back to " + (root.update.previous || "")
                    onClicked: { goBackNote.text = root.mixer.go_back() }
                }
            }
            Note { id: goBackNote; visible: text !== "" }
            Note {
                visible: !!root.settings.skipped_version
                text: "Skipped: " + (root.settings.skipped_version || "") + ". The daily check does not offer it; a newer version is offered as usual, and Check for updates still shows it."
            }
            Heading { text: "Your settings" }
            Note { text: "Save your channels, effects and choices to a file, use a file saved before, or go back to how they were earlier (Sluice keeps the last few versions, and a copy before each new version)." }
            RowLayout {
                spacing: 8
                Button { text: "Export…"; onClicked: exportDialog.open() }
                Button { text: "Import…"; onClicked: importDialog.open() }
            }
            Label { text: "Restore earlier settings"; color: Theme.text2; font.family: Theme.textFamily }
            RowLayout {
                spacing: 8
                ComboBox {
                    id: backupList
                    Layout.preferredWidth: 340
                    property var items: []
                    model: items.length ? items.map(function(b) { return b.label }) : ["No earlier versions yet"]
                    enabled: items.length > 0
                    Component.onCompleted: refresh()
                    function refresh() { items = root.mixer ? JSON.parse(root.mixer.backups() || "[]") : [] }
                    Accessible.name: "Earlier settings"
                }
                Button {
                    text: "Restore"
                    enabled: backupList.items.length > 0
                    onClicked: { fileNote.text = root.mixer.import_settings(backupList.items[backupList.currentIndex].path); backupList.refresh() }
                }
            }
            Note { id: fileNote; visible: text !== "" }
            Platform.FileDialog {
                id: exportDialog
                title: "Export settings"
                fileMode: Platform.FileDialog.SaveFile
                nameFilters: ["Settings (*.json)"]
                currentFile: "file://" + root.home + "/sluice-settings.json"
                onAccepted: fileNote.text = root.mixer.export_settings(file.toString())
            }
            Platform.FileDialog {
                id: importDialog
                title: "Import settings"
                fileMode: Platform.FileDialog.OpenFile
                nameFilters: ["Settings (*.json)"]
                onAccepted: { fileNote.text = root.mixer.import_settings(file.toString()); backupList.refresh() }
            }
            Heading { text: "Closing the window" }
            ComboBox {
                Layout.preferredWidth: 340
                model: ["Keep Sluice running in the tray", "Quit Sluice"]
                currentIndex: root.settings.close_action === "quit" ? 1 : 0
                onActivated: function(i) { if (root.mixer) root.mixer.choose_setting("close_action", JSON.stringify(i ? "quit" : "tray")) }
                Accessible.name: "When the window is closed"
            }
        }
    }
}
