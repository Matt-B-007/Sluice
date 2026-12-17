// SPDX-License-Identifier: GPL-3.0-or-later
// Settings (0.15.0-beta.29: five sections, the fewest choices that matter; widgets, controllers, readouts, smoothness,
// level units, the minimize and tray-icon choices went, and updates are one choice)
// (0.15.0-beta.24: six sections, a search, pictures of the looks, and the short choices as buttons side by side;
// 0.15.0-beta.19: one design for everyone, in four sections). Until beta.18 there were two Settings pages, this
// long single column and a KDE (Kirigami) one, with the choices in a different order; testers found it confusing. Now: a
// list of sections on the left (Look, Your desktop, Updates, Your settings), each choice's name and a short
// note on the left of it and the control on the right, and only the choices for the look in use (the accent colour for
// Console, the background for Glass). The delay (buffer) moved to Audio health in the main window; the
// settings that were in the Help menu are here. `action` asks the main window for what it does (dialogs, the window).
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
    property int section: 0
    signal action(string what)
    readonly property var sections: ["Look", "Sound", "Desktop", "Updates", "Backup and reset"]
    // the search: each choice's name, its section, and other words people may look for it by
    property string query: ""
    readonly property var findable: [
        ["Look", 0, "console clean glass theme style appearance"], ["Frost", 0, "glass blur"], ["Background", 0, "wallpaper picture glass"],
        ["Accent colour", 0, "color highlight"], ["Text size", 0, "font bigger accessibility"], ["Reduce effects", 0, "glow animation accessibility power"],
        ["Delay", 1, "buffer latency crackle crackling automatic"], ["Voice apps use Sluice: Mic", 1, "discord zoom microphone"],
        ["OBS gets all your channels", 1, "obs desktop audio stream"], ["Lower music while I talk", 1, "duck ducking music voice"],
        ["Start Sluice when I log in", 2, "autostart login boot"], ["When I close the window", 2, "tray quit"],
        ["Updates", 3, "update version automatic daily check"], ["Channel", 3, "beta stable update"],
        ["Save or use a file", 4, "export import backup"], ["Go back to earlier settings", 4, "restore backup undo"],
        ["Folders", 4, "logs settings folder"], ["Start over", 4, "reset defaults"], ["Uninstall", 4, "remove delete"]]
    readonly property var found: {
        var q = query.trim().toLowerCase()
        if (!q) return []
        return findable.filter(function(f) { return (f[0] + " " + f[2]).toLowerCase().indexOf(q) >= 0 })
    }
    readonly property string home: Platform.StandardPaths.writableLocation(Platform.StandardPaths.HomeLocation).toString().replace("file://", "")
    readonly property bool console_: (settings.look || "clean") === "console"
    readonly property bool glass: !console_ && (settings.glass || 0) > 0
    readonly property bool wide: width >= 600
    property string autostart: "off"
    function refreshAutostart() { if (mixer) autostart = mixer.autostart_state() || "off" }
    Component.onCompleted: refreshAutostart()
    onVisibleChanged: if (visible) refreshAutostart()
    implicitWidth: 720
    implicitHeight: 600

    function set(key, value) { if (root.mixer) root.mixer.choose_setting(key, JSON.stringify(value)) }

    component Note: Label { font.family: Theme.textFamily; font.pixelSize: Theme.px(12); color: Theme.dim; wrapMode: Text.WordWrap; Layout.fillWidth: true }
    component Heading: Label { font.family: Theme.textFamily; font.pixelSize: Theme.px(20); font.weight: Font.DemiBold; color: Theme.text; bottomPadding: 6 }
    // one choice: its name and note on the left, the control on the right (under the name when the window is narrow)
    component Line: GridLayout {
        id: line
        property string name: ""
        property string note: ""
        default property alias control: holder.data
        Layout.fillWidth: true
        columns: root.wide ? 2 : 1
        columnSpacing: 18
        rowSpacing: 6
        ColumnLayout {
            Layout.preferredWidth: root.wide ? 220 : -1
            Layout.maximumWidth: root.wide ? 220 : 10000
            Layout.fillWidth: !root.wide
            Layout.alignment: Qt.AlignTop
            spacing: 2
            Label { text: line.name; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(14); wrapMode: Text.WordWrap; Layout.fillWidth: true }
            Label { visible: line.note !== ""; text: line.note; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap; Layout.fillWidth: true }
        }
        ColumnLayout { id: holder; Layout.fillWidth: true; Layout.alignment: Qt.AlignTop; spacing: 6 }
    }
    // buttons in Sluice's look (Qt's own were flat grey boxes)
    component Push: Button {
        id: push
        implicitHeight: 32
        leftPadding: 14; rightPadding: 14
        background: Rectangle {
            radius: Theme.clean ? 9 : 0
            color: !push.enabled ? "transparent" : push.down ? Qt.rgba(1, 1, 1, 0.16) : push.hovered ? Qt.rgba(1, 1, 1, 0.11) : Qt.rgba(1, 1, 1, 0.07)
            border.color: push.activeFocus ? Theme.accent : (Theme.clean ? Theme.edgeHi : Theme.accent)
            opacity: push.enabled ? 1 : 0.45
        }
        contentItem: Label {
            text: push.text; horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
            color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); opacity: push.enabled ? 1 : 0.5
        }
    }
    // a short choice as buttons side by side (0.15.0-beta.24: these were drop-down lists)
    component Seg: Row {
        id: seg
        property var options: []     // [[value, label], ...]
        property var current
        signal picked(var value)
        spacing: 6
        Repeater {
            model: seg.options
            HudButton {
                required property var modelData
                text: modelData[1]
                checkable: true
                checked: seg.current === modelData[0]
                tone: Theme.text
                onClicked: seg.picked(modelData[0])
            }
        }
    }
    component Gap: Rectangle { Layout.fillWidth: true; Layout.topMargin: 6; Layout.bottomMargin: 6; height: 1; color: Theme.edge }
    component Page: Flickable {
        default property alias body: pageColumn.data
        contentHeight: pageColumn.implicitHeight + 40
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
        ColumnLayout { id: pageColumn; x: 24; y: 20; width: parent.width - 48; spacing: 14 }
    }

    Rectangle { anchors.fill: parent; color: Theme.clean ? "#1c1e24" : "#0b0e13" }

    // the sections
    Rectangle {
        id: side
        width: root.wide ? 220 : 0
        visible: root.wide
        anchors.top: parent.top; anchors.bottom: parent.bottom
        color: Theme.clean ? "#17191e" : "#080a0e"
        Column {
            anchors.fill: parent; anchors.margins: 12; anchors.topMargin: 18
            spacing: 4
            TextField {
                id: search
                width: parent.width
                placeholderText: "Search settings"
                text: root.query
                onTextEdited: root.query = text
                color: Theme.text
                font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
                Accessible.name: "Search settings"
                background: Rectangle {
                    radius: Theme.clean ? 9 : 0
                    color: Theme.clean ? "#121418" : "#05080c"
                    border.color: search.activeFocus ? Theme.accent : (Theme.clean ? Qt.rgba(1, 1, 1, 0.1) : "#2a3748")
                }
            }
            Item { width: 1; height: 8 }
            // what the search found: a click goes to its section
            Repeater {
                model: root.found
                Rectangle {
                    required property var modelData
                    width: parent.width; height: 44
                    radius: Theme.clean ? 9 : 0
                    color: hit.containsMouse ? Qt.rgba(1, 1, 1, 0.06) : "transparent"
                    activeFocusOnTab: true
                    Accessible.role: Accessible.Link
                    Accessible.name: modelData[0] + ", in " + root.sections[modelData[1]]
                    Keys.onReturnPressed: { root.section = modelData[1]; root.query = "" }
                    Column {
                        anchors.verticalCenter: parent.verticalCenter; x: 12; width: parent.width - 18
                        Text { width: parent.width; text: modelData[0]; elide: Text.ElideRight; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13) }
                        Text { width: parent.width; text: root.sections[modelData[1]]; elide: Text.ElideRight; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
                    }
                    MouseArea { id: hit; anchors.fill: parent; hoverEnabled: true; onClicked: { root.section = modelData[1]; root.query = "" } }
                }
            }
            Text {
                visible: root.query.trim() !== "" && root.found.length === 0
                width: parent.width; wrapMode: Text.WordWrap
                text: "Nothing called that. Try another word."
                color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
            }
            Repeater {
                model: root.query.trim() === "" ? root.sections : []
                Rectangle {
                    required property string modelData
                    required property int index
                    width: parent.width; height: 40
                    radius: Theme.clean ? 9 : 0
                    color: root.section === index ? (Theme.clean ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.16)) : (pick.containsMouse ? Qt.rgba(1, 1, 1, 0.04) : "transparent")
                    border.color: activeFocus ? Theme.accent : "transparent"
                    activeFocusOnTab: true
                    Keys.onReturnPressed: root.section = index
                    Keys.onSpacePressed: root.section = index
                    Accessible.role: Accessible.PageTab
                    Accessible.name: modelData
                    Accessible.selected: root.section === index
                    Rectangle { visible: root.section === index && !Theme.clean; width: 3; height: parent.height; color: Theme.accent }
                    Text {
                        anchors.verticalCenter: parent.verticalCenter; x: 12; width: parent.width - 18
                        text: modelData; elide: Text.ElideRight
                        color: root.section === index ? Theme.text : Theme.text2
                        font.family: Theme.textFamily; font.pixelSize: Theme.px(14); font.weight: root.section === index ? Font.DemiBold : Font.Normal
                    }
                    MouseArea { id: pick; anchors.fill: parent; hoverEnabled: true; onClicked: root.section = index }
                }
            }
        }
    }
    // (narrow windows: the sections as a list at the top)
    SluiceCombo {
        id: narrowPick
        visible: !root.wide
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 12
        model: root.sections
        currentIndex: root.section
        onActivated: function(i) { root.section = i }
        Accessible.name: "Settings section"
    }

    StackLayout {
        anchors.left: side.right; anchors.right: parent.right; anchors.bottom: parent.bottom
        anchors.top: root.wide ? parent.top : narrowPick.bottom
        currentIndex: root.section

        // ------------------------------------------------------------------------------------------------- Look
        Page {
            Heading { text: "Look" }
            // the three looks, each as a small picture of itself (0.15.0-beta.24: they were three small round buttons)
            Flow {
                Layout.fillWidth: true
                spacing: 14
                Repeater {
                    model: [["console", 0, "Console", "Cut corners and glowing dials"], ["clean", 0, "Clean", "Rounded and calm"],
                            ["clean", 0.5, "Glass", "Clean over a picture"]]
                    LookCard {
                        required property var modelData
                        look: modelData[0]; frosted: modelData[1] > 0; name: modelData[2]; note: modelData[3]
                        backdrop: Theme.dataDir ? Theme.dataDir + "look/background-vivid.jpg" : ""
                        chosen: (root.settings.look || "clean") === modelData[0] && ((root.settings.glass || 0) > 0) === (modelData[1] > 0)
                        onPicked: if (root.mixer) root.mixer.choose_look(modelData[0], modelData[1] > 0 ? Math.max(0.5, root.settings.glass || 0) : 0)
                    }
                }
            }
            Line {
                visible: root.glass
                name: "Frost"
                note: "From nearly clear glass to milky."
                Slider {
                    id: frostSlider
                    Layout.fillWidth: true
                    from: 0.1; to: 1; stepSize: 0.05
                    value: root.settings.glass || 0.5
                    // (the blur is made again for each amount, so it follows on letting go)
                    onPressedChanged: if (!pressed && root.mixer) root.mixer.choose_look("clean", value)
                    Accessible.name: "Frost"
                }
            }
            Line {
                visible: root.glass
                name: "Background"
                note: "Behind the Glass look."
                RowLayout {
                    spacing: 8
                    SluiceCombo {
                        Layout.fillWidth: true
                        model: ["Vivid", "Aurora", "Midnight", "Graphite", "Your picture"]
                        selected: Math.max(0, ["vivid", "aurora", "midnight", "graphite", "picture"].indexOf(root.settings.wallpaper || "vivid"))
                        onActivated: function(i) {
                            if (i === 4 && !root.settings.wallpaper_picture) pictureDialog.open()
                            else if (root.mixer) root.mixer.choose_wallpaper(["vivid", "aurora", "midnight", "graphite", "picture"][i])
                        }
                        Accessible.name: "Background"
                    }
                    Push { text: "Picture…"; onClicked: pictureDialog.open(); Accessible.name: "Choose your own picture" }
                }
                Note { id: pictureNote; visible: text !== "" }
            }
            Platform.FileDialog {
                id: pictureDialog
                title: "Choose a picture"
                fileMode: Platform.FileDialog.OpenFile
                nameFilters: ["Pictures (*.png *.jpg *.jpeg *.webp)"]
                onAccepted: { var why = root.mixer.choose_picture(file.toString()); if (why) pictureNote.text = why }
            }
            Line {
                visible: root.console_
                name: "Accent colour"
                note: "Buttons, outlines and highlights."
                Row {
                    spacing: 10
                    Repeater {
                        model: Theme.accentNames
                        Rectangle {
                            required property var modelData
                            readonly property bool chosen: (root.settings.accent || "plasma") === modelData[0]
                            width: 28; height: 28
                            radius: Theme.clean ? 14 : 0
                            color: Theme.accents[modelData[0]]
                            border.color: chosen ? Theme.text : Qt.rgba(1, 1, 1, 0.15)
                            border.width: chosen ? 2 : 1
                            activeFocusOnTab: true
                            Accessible.role: Accessible.RadioButton
                            Accessible.name: "Accent colour: " + modelData[1]
                            Accessible.checked: chosen
                            Keys.onSpacePressed: root.set("accent", modelData[0])
                            ToolTip.visible: swatch.containsMouse
                            ToolTip.text: modelData[1]
                            MouseArea { id: swatch; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.set("accent", modelData[0]) }
                        }
                    }
                }
            }
            Gap {}
            Line {
                name: "Text size"
                Seg {
                    options: [["normal", "Normal"], ["large", "Large"], ["larger", "Larger"]]
                    current: root.settings.text_size || "normal"
                    onPicked: function(v) { root.set("text_size", v) }
                    Accessible.name: "Text size"
                }
            }
            Line {
                name: "Reduce effects"
                note: "No glows, and the lightest redrawing (15 times a second instead of 30)."
                SluiceSwitch {
                    checked: !!root.settings.reduce_effects
                    onToggled: root.set("reduce_effects", checked)
                    Accessible.name: "Reduce effects"
                }
            }
        }

        // ------------------------------------------------------------------------------------------------ Sound
        Page {
            Heading { text: "Sound" }
            Line {
                name: "Delay"
                note: "How much sound PipeWire holds. Auto leaves it to PipeWire; larger stops crackles, with a little more delay. It changes at once. Audio health on the main window suggests one if the sound crackles."
                Seg {
                    options: [[0, "Auto"], [256, "5 ms"], [512, "11 ms"], [1024, "21 ms"], [2048, "43 ms"]]
                    current: root.settings.buffer_frames || 0
                    onPicked: function(v) { root.set("buffer_frames", v) }
                    Accessible.name: "Delay"
                }
            }
            Gap {}
            Line {
                name: "Voice apps use Sluice: Mic"
                note: "Discord, Zoom, Teams and calls that pick your microphone by name get your effects and Sluice's mute."
                SluiceSwitch { checked: root.settings.voice_mic_auto !== false; onToggled: root.set("voice_mic_auto", checked); Accessible.name: "Voice apps use Sluice: Mic" }
            }
            Line {
                name: "Lower music while I talk"
                note: "Music goes down by 12 dB while your microphone hears you, and back up a moment after you stop. For a channel called Music."
                SluiceSwitch { checked: !!root.settings.duck_music; onToggled: root.set("duck_music", checked); Accessible.name: "Lower music while I talk" }
            }
            Line {
                name: "OBS gets all your channels"
                note: "OBS's Desktop Audio becomes everything but your mic."
                SluiceSwitch { checked: root.settings.obs_desktop_auto !== false; onToggled: root.set("obs_desktop_auto", checked); Accessible.name: "OBS gets all your channels" }
            }
            // (0.15.0-beta.29: Set up your apps is the top bar's Set up apps button only)
        }

        // ---------------------------------------------------------------------------------------------- Desktop
        Page {
            Heading { text: "Desktop" }
            Line {
                name: "Start Sluice when I log in"
                SluiceCombo {
                    Layout.fillWidth: true
                    model: ["No", "Yes, with its window", "Yes, in the tray"]
                    selected: Math.max(0, ["off", "window", "minimized"].indexOf(root.autostart))
                    onActivated: function(i) {
                        if (root.mixer) root.mixer.cli(JSON.stringify(["--autostart", ["off", "window", "minimized"][i]]))
                        root.refreshAutostart()
                    }
                    Accessible.name: "Start Sluice when I log in"
                }
            }
            Line {
                name: "When I close the window"
                SluiceCombo {
                    Layout.fillWidth: true
                    model: ["Keep Sluice running in the tray", "Quit Sluice"]
                    selected: root.settings.close_action === "quit" ? 1 : 0
                    onActivated: function(i) { root.set("close_action", i ? "quit" : "tray") }
                    Accessible.name: "When I close the window"
                }
            }
        }

        // ---------------------------------------------------------------------------------------------- Updates
        Page {
            Heading { text: "Updates" }
            Note { text: root.update.message || ("This is Sluice " + (root.mixer ? root.mixer.version : "") + ".") ; font.pixelSize: Theme.px(14); color: Theme.text2 }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Push {
                    text: root.update.state === "checking" ? "Checking…" : root.update.state === "downloading" ? "Downloading…" : "Check for updates"
                    enabled: root.update.state !== "checking" && root.update.state !== "downloading"
                    onClicked: root.mixer.check_for_update(false)
                }
                Push {
                    visible: root.update.state === "available" && !!root.update.can_install
                    text: "Download Sluice " + (root.update.version || "")
                    onClicked: root.mixer.check_for_update(true)
                }
                Push { visible: root.update.state === "ready"; text: "Restart now"; onClicked: root.mixer.restart() }
                Push {
                    visible: root.update.state === "available" && root.update.version !== (root.settings.skipped_version || "")
                    text: "Skip this version"
                    onClicked: root.set("skipped_version", root.update.version || "")
                }
                Push {
                    visible: !!root.update.previous
                    text: "Go back to " + (root.update.previous || "")
                    onClicked: { goBackNote.text = root.mixer.go_back() }
                }
            }
            Note { id: goBackNote; visible: text !== "" }
            Note {
                visible: !!root.settings.skipped_version
                text: "Skipped: " + (root.settings.skipped_version || "") + ". The daily check does not offer it; a newer one is offered as usual."
            }
            Gap {}
            // (0.15.0-beta.29: one choice; it was a daily-check switch and an install-by-themselves switch)
            Line {
                name: "Updates"
                SluiceCombo {
                    Layout.fillWidth: true
                    model: ["Only when I check", "Tell me when there is one", "Put them in by themselves"]
                    selected: root.settings.auto_update ? 2 : root.settings.check_daily ? 1 : 0
                    onActivated: function(i) { root.set("check_daily", i > 0); root.set("auto_update", i === 2) }
                    Accessible.name: "Updates"
                }
            }
            Note { text: "Signed updates are checked once a day; put in by themselves, Sluice restarts into the new one when you next close it." }
            Line {
                name: "Channel"
                note: "Beta gets test versions before everyone else."
                SluiceCombo {
                    Layout.fillWidth: true
                    model: ["Stable", "Beta"]
                    selected: root.settings.update_channel === "beta" ? 1 : 0
                    onActivated: function(i) { root.set("update_channel", i ? "beta" : "stable") }
                    Accessible.name: "Update channel"
                }
            }
        }

        // ---------------------------------------------------------------------------------------- Your settings
        Page {
            Heading { text: "Backup and reset" }
            Line {
                name: "Save or use a file"
                note: "Your channels, effects and choices, to keep or to move to another computer."
                RowLayout {
                    spacing: 8
                    Push { text: "Export…"; onClicked: exportDialog.open() }
                    Push { text: "Import…"; onClicked: importDialog.open() }
                }
            }
            Line {
                name: "Go back to earlier settings"
                note: "Sluice keeps the last few, and a copy before each new version."
                SluiceCombo {
                    id: backupList
                    Layout.fillWidth: true
                    property var items: []
                    model: items.length ? items.map(function(b) { return b.label }) : ["None yet"]
                    enabled: items.length > 0
                    Component.onCompleted: refresh()
                    function refresh() { items = root.mixer ? JSON.parse(root.mixer.backups() || "[]") : [] }
                    Accessible.name: "Earlier settings"
                }
                Push {
                    text: "Restore these"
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
                // (0.15.0-beta.29: it opened with no folder and no name in some file pickers; both are given, and the name has the day)
                folder: "file://" + root.home
                currentFile: "file://" + root.home + "/sluice-settings-" + new Date().toISOString().slice(0, 10) + ".json"
                onAccepted: fileNote.text = root.mixer.export_settings(file.toString())
            }
            Platform.FileDialog {
                id: importDialog
                title: "Import settings"
                fileMode: Platform.FileDialog.OpenFile
                nameFilters: ["Settings (*.json)"]
                folder: "file://" + root.home
                onAccepted: { fileNote.text = root.mixer.import_settings(file.toString()); backupList.refresh() }
            }
            Line {
                name: "Folders"
                RowLayout {
                    spacing: 8
                    Push { text: "Settings folder"; onClicked: Qt.openUrlExternally(root.mixer.folder("settings")) }
                    Push { text: "Logs folder"; onClicked: Qt.openUrlExternally(root.mixer.folder("logs")) }
                }
            }
            Gap {}
            Line {
                name: "Start over"
                note: "Every setting back to how a fresh Sluice starts. Your current ones are kept as a copy."
                Push { visible: !resetAsk.visible; text: "Reset all settings…"; onClicked: { resetAsk.visible = true; fileNote.text = "" } }
            }
            // (0.15.0-beta.29: asked here, in Settings; the question opened in the main window, behind this one)
            ColumnLayout {
                id: resetAsk
                visible: false
                Layout.fillWidth: true
                spacing: 8
                Note { text: "Put every setting back to how a fresh Sluice starts: the default channels, levels, effects, look and options? Your current settings are kept, and Go back to earlier settings brings them back."; color: Theme.text2 }
                RowLayout {
                    spacing: 8
                    Push { text: "Cancel"; onClicked: resetAsk.visible = false }
                    Push { text: "Reset"; onClicked: { resetAsk.visible = false; fileNote.text = root.mixer.reset_settings(); backupList.refresh() } }
                }
            }
            Line {
                name: "Uninstall"
                note: "Takes Sluice off this computer; you choose whether your settings stay."
                Push { text: "Uninstall Sluice…"; onClicked: root.action("uninstall") }
            }
        }
    }
}
