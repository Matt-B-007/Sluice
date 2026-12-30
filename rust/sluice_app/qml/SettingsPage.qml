// SPDX-License-Identifier: GPL-3.0-or-later
// Settings (0.16.0-beta.10, the System tab before): six sections in a list on the left, one shown at a time: Sound (with how the
// sound is, at the top), Streaming and calls, Startup and display, Updates, Backup and reset, Help. Settings save as you
// change them. Coral only on what cannot be undone. The search is the window's own (Ctrl+K).
import QtQuick
import QtQuick.Controls
import Qt.labs.platform as Platform
import Sluice

Item {
    id: root
    property var win: null
    readonly property var mixer: win.mixer
    readonly property var settings: win.settings
    readonly property var update: win.update
    readonly property var h: win.health
    property int section: 0
    signal action(string what)
    readonly property var sections: [["Sound", "audio-lines"], ["Streaming and calls", "radio"], ["Startup and display", "app-window"], ["Updates", "download"], ["Backup and reset", "archive"], ["Help", "circle-question-mark"]]
    readonly property bool wide: width >= 760
    readonly property real rowWidth: page.width - 32
    property string autostart: "off"
    function refreshAutostart() { if (!mixer.demo) autostart = mixer.autostart_state() || "off" }
    Component.onCompleted: refreshAutostart()
    onVisibleChanged: if (visible) { refreshAutostart(); backupList.refresh() }
    onSectionChanged: scroller.contentY = 0
    function set(key, value) { mixer.choose_setting(key, JSON.stringify(value)) }
    readonly property string home: Platform.StandardPaths.writableLocation(Platform.StandardPaths.HomeLocation).toString().replace("file://", "")
    // every setting, for the search: [{name, note, words, section, row}, …]
    function allRows() {
        var out = []
        function look(item, k) {
            for (var i = 0; i < item.children.length; i++) {
                var c = item.children[i]
                if (c.isSetting === true) { if (c.name !== "" && c.offered) out.push({ name: c.name, note: c.note, words: c.words, section: k, row: c }) }
                else look(c, k)
            }
        }
        for (var k = 0; k < parts.children.length; k++) look(parts.children[k], k)
        return out
    }
    function goTo(row, k) {
        section = k
        Qt.callLater(function() {
            var y = row.mapToItem(page, 0, 0).y
            scroller.contentY = Math.max(0, Math.min(scroller.contentHeight - scroller.height, y - 60))
            row.light()
        })
    }

    Column {   // the sections
        id: nav
        visible: root.wide
        x: 10; y: 16; width: 206; spacing: 2
        Repeater {
            model: root.sections
            Item {
                id: entry
                required property var modelData
                required property int index
                readonly property string text: modelData[0]
                readonly property bool chosen: root.section === index
                signal clicked()
                onClicked: root.section = index
                width: nav.width; height: Theme.px(36)
                activeFocusOnTab: true
                Accessible.role: Accessible.PageTab
                Accessible.name: modelData[0]
                Accessible.selected: chosen
                Keys.onReturnPressed: clicked()
                Keys.onSpacePressed: clicked()
                Rectangle { anchors.fill: parent; radius: 8; color: entry.chosen ? Theme.chosen : entryMouse.containsMouse ? Theme.hover : "transparent"; border.color: entry.activeFocus ? Theme.dim : "transparent" }
                Icon { x: 11; anchors.verticalCenter: parent.verticalCenter; name: entry.modelData[1]; color: entry.chosen ? "#ffffff" : "#c9cacd" }
                Words { x: 38; width: parent.width - 44; elide: Text.ElideRight; anchors.verticalCenter: parent.verticalCenter; text: entry.modelData[0]; weight: entry.chosen ? 1 : 0; color: entry.chosen ? "#ffffff" : "#c9cacd" }
                MouseArea { id: entryMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: entry.clicked() }
            }
        }
    }
    Rectangle { visible: root.wide; x: 226; width: 1; height: parent.height; color: Theme.rule }
    SluiceCombo {   // (a narrow window: the sections as a list to open)
        id: navBox
        visible: !root.wide
        x: 14; y: 12; width: parent.width - 28; height: Theme.px(34)
        model: root.sections.map(function(s) { return s[0] })
        selected: root.section
        onActivated: function(i) { root.section = i }
        Accessible.name: "The section of the settings"
    }
    Flickable {
        id: scroller
        x: root.wide ? 227 : 0; y: root.wide ? 0 : navBox.y + navBox.height + 2
        width: root.width - x; height: root.height - y
        contentHeight: page.height + 44
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: scroller.contentHeight > scroller.height + 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff; width: 8 }
        Column {
            id: page
            x: (scroller.width - width) / 2; y: root.wide ? 22 : 12
            width: Math.min(720, scroller.width - (root.wide ? 48 : 30))
            spacing: 14
            Words { visible: root.wide; text: root.sections[root.section][0]; size: 20; weight: 2; Accessible.role: Accessible.Heading }
            Item {
                id: parts
                width: parent.width
                height: children[root.section].height

                // ------------------------------------------------------------------------------------ Sound
                Column {
                    width: parent.width; visible: root.section === 0
                    Rectangle {   // how the sound is
                        width: parent.width; height: healthRow.height + (crackles.visible ? crackles.height : 0)
                        radius: 11; color: Theme.group; border.color: "#12ffffff"
                        Item {
                            id: healthRow
                            x: 16; width: parent.width - 32; height: Math.max(62, healthWords.height + 20 + (stacked ? checkButtons.height + 10 : 0))
                            readonly property bool stacked: width < 460
                            Icon { id: healthIcon; y: healthRow.stacked ? 14 : (parent.height - height) / 2; name: root.win.healthIcon; size: 20; color: root.win.healthColor }
                            Column {
                                id: healthWords
                                x: 34; y: healthRow.stacked ? 10 : (parent.height - height) / 2
                                width: parent.width - x - (healthRow.stacked ? 0 : checkButtons.width + 12)
                                Words { text: root.win.healthTitle; width: parent.width; wrapMode: Text.WordWrap }
                                Words { width: parent.width; wrapMode: Text.WordWrap; size: 12; color: Theme.dim; text: root.win.healthLine }
                            }
                            Row {
                                id: checkButtons
                                x: healthRow.stacked ? 34 : parent.width - width
                                y: healthRow.stacked ? healthWords.y + healthWords.height + 8 : (parent.height - height) / 2
                                spacing: 8
                                HudButton {   // (after crackles: the delay that would stop them)
                                    visible: !!root.h.offer && root.h.offer > (root.h.frames || 0)
                                    height: Theme.px(28); checked: true; text: "Use " + (root.h.offer_delay || "")
                                    onClicked: root.set("buffer_frames", root.h.offer)
                                    Accessible.name: "Fewer crackles: use a delay of " + (root.h.offer_delay || "")
                                }
                                HudButton { visible: !root.win.soundRuns; height: Theme.px(28); text: "Look again"; onClicked: root.mixer.refresh_audio() }
                                HudButton { visible: root.win.fixes.length > 0 && root.win.soundRuns; height: Theme.px(28); checked: true; text: root.win.fixes.length === 1 ? "Fix it" : "Show them"; onClicked: root.win.openFixes() }
                                HudButton { height: Theme.px(28); text: "Check my setup"; onClicked: root.action("check") }
                            }
                        }
                        Column {   // the last ten minutes, one bar for each ten seconds (only when there were crackles)
                            id: crackles
                            readonly property var bars: root.h.bars || []
                            visible: bars.some(function(n) { return n > 0 })
                            x: 16; y: healthRow.height; width: parent.width - 32
                            Words { text: "Crackles, the last 10 minutes"; size: 12; color: Theme.dim; bottomPadding: 5 }
                            Row {
                                id: strip
                                width: parent.width; height: 16; spacing: 2
                                Repeater {
                                    model: 60
                                    Rectangle {
                                        required property int index
                                        readonly property int n: crackles.bars[index] || 0
                                        width: (strip.width - 118) / 60; height: n > 0 ? strip.height : 3; radius: 1
                                        anchors.bottom: parent ? parent.bottom : undefined
                                        color: n >= 8 ? Theme.stream : n > 0 ? Theme.yellow : "#24ffffff"
                                    }
                                }
                                Accessible.role: Accessible.StaticText
                                Accessible.name: "The last ten minutes: " + (root.h.minute || 0) + " crackles in the last minute"
                            }
                            Item { width: 1; height: 14 }
                        }
                    }
                    SettingsGroup {
                        title: "Devices"
                        SettingRow { first: true; name: "Microphone"; words: "input mic device"; DevicePick { width: Math.min(280, root.rowWidth); win: root.win; kind: "input" } }
                        SettingRow { name: "Headphones"; words: "output speakers device"; DevicePick { width: Math.min(280, root.rowWidth); win: root.win; kind: "output" } }
                    }
                    SettingsGroup {
                        title: "Playback"
                        SettingRow {
                            first: true; name: "Delay"; note: "Lower feels quicker. Raise it if you hear crackles."; words: "buffer latency crackle crackling automatic"
                            SegButtons {
                                maxWidth: root.rowWidth
                                options: [[0, "Auto", "Auto"], [256, "5 ms", "5"], [512, "11 ms", "11"], [1024, "21 ms", "21"], [2048, "43 ms", "43"]]
                                current: root.settings.buffer_frames || 0
                                onPicked: function(v) { root.set("buffer_frames", v) }
                            }
                        }
                        SettingRow { name: "Lower music while I talk"; note: "The other channels have this in their own panel"; words: "duck ducking"; toggle: duck; SluiceSwitch { id: duck; checked: !!root.settings.duck_music; onToggled: root.set("duck_music", checked); Accessible.name: "Lower music while I talk" } }
                    }
                }
                // ---------------------------------------------------------------------- Streaming and calls
                Column {
                    width: parent.width; visible: root.section === 1
                    SettingsGroup {
                        SettingRow { first: true; name: "OBS"; note: root.win.obs.status === "connected" ? "Connected" + (root.win.obs.version ? ", OBS " + root.win.obs.version : "") : root.win.obs.status === "wrong-password" ? "OBS did not take the password in its own settings" : "Sluice connects by itself when OBS opens"; words: "stream broadcast websocket"; HudButton { height: Theme.px(28); text: "Set up OBS"; onClicked: root.action("obs") } }
                        SettingRow { name: "OBS gets all your channels"; note: "A fresh OBS hears everything but your mic, with nothing to set up"; words: "desktop audio stream"; toggle: obsAll; SluiceSwitch { id: obsAll; checked: root.settings.obs_desktop_auto !== false; onToggled: root.set("obs_desktop_auto", checked); Accessible.name: "OBS gets all your channels" } }
                        SettingRow { name: "Voice chats use my Sluice mic"; note: "Discord and others get your voice settings and your mutes"; words: "discord zoom teams microphone apps"; toggle: voiceMic; SluiceSwitch { id: voiceMic; checked: root.settings.voice_mic_auto !== false; onToggled: root.set("voice_mic_auto", checked); Accessible.name: "Voice chats use my Sluice mic" } }
                        SettingRow {
                            name: "Show a small bar over my game"
                            note: root.win.barFails ? "It needs KDE Plasma, which keeps it above a game" : root.settings.live_bar && root.settings.live_bar !== "never" ? "Drag it where you like. Viewers see it only if OBS captures your whole screen." : "How long you're live, your mic, Game and Music"
                            words: "live bar overlay top game time screen small"
                            SegButtons { maxWidth: root.rowWidth; options: [["never", "Never", "Never"], ["live", "While live", "Live"], ["always", "Always", "Always"]]; current: root.settings.live_bar || "never"; onPicked: function(v) { root.set("live_bar", v) } }
                        }
                        SettingRow { name: "Tell me if I talk while muted"; note: "While you are live, also when only your viewers don't hear you"; words: "warning microphone"; toggle: tell; SluiceSwitch { id: tell; checked: root.settings.warn_talking_muted !== false; onToggled: root.set("warn_talking_muted", checked); Accessible.name: "Tell me if I talk while muted" } }
                    }
                    SettingsGroup {
                        title: "Your apps"
                        SettingRow { first: true; name: "Set up your apps"; note: root.win.appsAttention ? root.win.appsAttention + (root.win.appsAttention === 1 ? " thing needs a look" : " things need a look") : "Checks Discord, OBS, games and browsers one by one"; words: "discord obs help"; HudButton { height: Theme.px(28); text: "Open"; checked: root.win.appsAttention > 0; onClicked: root.action("apps") } }
                    }
                }
                // ---------------------------------------------------------------------- Startup and display
                Column {
                    width: parent.width; visible: root.section === 2
                    SettingsGroup {
                        SettingRow {
                            first: true; name: "Start Sluice when I log in"; words: "autostart login boot"
                            SegButtons {
                                maxWidth: root.rowWidth
                                options: [["off", "No", "No"], ["window", "With its window", "Window"], ["minimized", "In the tray", "Tray"]]
                                current: root.autostart
                                onPicked: function(v) { if (root.mixer.demo) { root.autostart = v; return } root.mixer.cli(JSON.stringify(["--autostart", v])); root.refreshAutostart() }
                            }
                        }
                        SettingRow {
                            name: "When I close the window"; words: "tray quit"
                            SegButtons { maxWidth: root.rowWidth; options: [["tray", "Keep it in the tray", "Tray"], ["quit", "Quit", "Quit"]]; current: root.settings.close_action === "quit" ? "quit" : "tray"; onPicked: function(v) { root.set("close_action", v) } }
                        }
                    }
                    SettingsGroup {
                        title: "Display"
                        SettingRow { first: true; name: "Text size"; words: "font bigger accessibility"; SegButtons { maxWidth: root.rowWidth; options: [["normal", "Normal"], ["large", "Large"], ["larger", "Larger"]]; current: root.settings.text_size || "normal"; onPicked: function(v) { root.set("text_size", v) } } }
                        SettingRow { name: "Reduce motion"; note: "Calmer meters, and a little less work for the computer"; words: "animation accessibility power effects"; toggle: calm; SluiceSwitch { id: calm; checked: !!root.settings.reduce_effects; onToggled: root.set("reduce_effects", checked); Accessible.name: "Reduce motion" } }
                    }
                }
                // ---------------------------------------------------------------------------------- Updates
                Column {
                    width: parent.width; visible: root.section === 3
                    SettingsGroup {
                        SettingRow {
                            first: true; name: "Sluice " + root.mixer.version; words: "version check update"
                            note: root.update.state === "checking" ? "Looking…" : root.update.state === "downloading" ? "Downloading " + (root.update.version || "") + "…" : root.update.state === "ready" ? (root.update.version || "The update") + " is ready. Your sound stops for a few seconds while Sluice restarts." : root.update.message || "Not looked for a newer one yet"
                            Row {
                                spacing: 8
                                HudButton { flat: true; height: Theme.px(28); visible: root.update.state === "available" && root.update.version !== (root.settings.skipped_version || ""); text: "Skip"; onClicked: root.set("skipped_version", root.update.version || ""); Accessible.name: "Skip version " + (root.update.version || "") }
                                HudButton { height: Theme.px(28); visible: root.update.state === "available" && !!root.update.can_install; checked: true; text: "Download"; onClicked: root.mixer.check_for_update(true) }
                                HudButton { height: Theme.px(28); visible: root.update.state === "ready"; checked: true; text: "Restart now"; onClicked: root.action("restart") }
                                HudButton { height: Theme.px(28); visible: ["ready", "available", "downloading"].indexOf(root.update.state || "") < 0; enabled: root.update.state !== "checking"; text: root.update.state === "error" ? "Try again" : "Check now"; onClicked: root.mixer.check_for_update(false) }
                            }
                        }
                        SettingRow {
                            name: "Look for updates"; words: "automatic daily check version"
                            SegButtons {
                                maxWidth: root.rowWidth
                                options: [[0, "When I check", "I check"], [1, "Tell me", "Tell me"], [2, "By themselves", "Auto"]]
                                current: root.settings.auto_update ? 2 : root.settings.check_daily ? 1 : 0
                                onPicked: function(i) { root.set("check_daily", i > 0); root.set("auto_update", i === 2) }
                            }
                        }
                        SettingRow { name: "Channel"; note: "Beta gets new things first"; words: "beta stable"; SegButtons { options: [["stable", "Stable"], ["beta", "Beta"]]; current: root.settings.update_channel === "beta" ? "beta" : "stable"; onPicked: function(v) { root.set("update_channel", v) } } }
                    }
                    SettingsGroup {
                        visible: !!root.update.previous
                        title: "Something wrong with this version?"
                        SettingRow { first: true; offered: !!root.update.previous; name: "Go back to " + (root.update.previous || "the one before"); note: goBackNote.text || "Your settings stay"; words: "rollback older version"; HudButton { height: Theme.px(28); text: "Go back"; onClicked: goBackNote.text = root.mixer.go_back() } }
                    }
                    Words { id: goBackNote; visible: false }
                }
                // ------------------------------------------------------------------------- Backup and reset
                Column {
                    width: parent.width; visible: root.section === 4
                    SettingsGroup {
                        SettingRow { first: true; name: "Settings file"; note: "Keep a copy, or use one you kept"; words: "export import backup"; Row { spacing: 8; HudButton { height: Theme.px(28); text: "Save a copy"; onClicked: { exportDialog.currentFile = "file://" + root.home + "/sluice-settings-" + Qt.formatDate(new Date(), "yyyy-MM-dd") + ".json"; exportDialog.open() } } HudButton { height: Theme.px(28); text: "Open"; onClicked: importDialog.open() } } }
                        SettingRow {
                            name: "Earlier settings"; note: "The last few, and one before each update"; words: "restore backup undo go back"
                            Row {
                                spacing: 8
                                SluiceCombo {
                                    id: backupList
                                    width: Math.min(190, root.rowWidth - 90); height: Theme.px(28)
                                    property var items: []
                                    model: items.length ? items.map(function(b) { return b.label }) : ["None yet"]
                                    enabled: items.length > 0
                                    Component.onCompleted: refresh()
                                    function refresh() { items = root.mixer.demo ? [] : JSON.parse(root.mixer.backups() || "[]") }
                                    Accessible.name: "Earlier settings"
                                }
                                HudButton { height: Theme.px(28); text: "Restore"; enabled: backupList.items.length > 0; onClicked: { fileNote.text = root.mixer.import_settings(backupList.items[backupList.currentIndex].path); backupList.refresh() } }
                            }
                        }
                        SettingRow { name: "Folders"; words: "logs settings folder"; Row { spacing: 8; HudButton { height: Theme.px(28); text: "Settings"; onClicked: Qt.openUrlExternally(root.mixer.folder("settings")); Accessible.name: "Open the settings folder" } HudButton { height: Theme.px(28); text: "Logs"; onClicked: Qt.openUrlExternally(root.mixer.folder("logs")); Accessible.name: "Open the logs folder" } } }
                    }
                    SettingsGroup {
                        title: "Careful"
                        SettingRow {
                            first: true; name: "Start over"; note: "Every setting back to new. Yours are kept as a copy."; words: "reset defaults"
                            HudButton {
                                height: Theme.px(28)
                                text: resetAsk ? "Reset, sure?" : "Reset"; tone: Theme.stream; checked: resetAsk
                                property bool resetAsk: false
                                // (0.16.0-beta.2) "sure?" lasts five seconds: it stayed armed, so a stray click later reset everything
                                Timer { id: resetDisarm; interval: 5000; onTriggered: parent.resetAsk = false }
                                onClicked: { if (!resetAsk) { resetAsk = true; resetDisarm.restart(); return } resetAsk = false; resetDisarm.stop(); fileNote.text = root.mixer.reset_settings(); backupList.refresh() }
                            }
                        }
                        SettingRow { name: "Remove Sluice"; note: "Shows what goes before anything does"; words: "uninstall delete"; HudButton { height: Theme.px(28); text: "Uninstall"; tone: Theme.stream; onClicked: root.action("uninstall") } }
                    }
                    Words { id: fileNote; visible: text !== ""; topPadding: 12; width: parent.width; wrapMode: Text.WordWrap; size: 12; color: Theme.text2 }
                }
                // ------------------------------------------------------------------------------------- Help
                Column {
                    width: parent.width; visible: root.section === 5
                    SettingsGroup {
                        SettingRow { first: true; name: "Report a problem"; note: "Makes one file you can read before you send it"; words: "bug"; HudButton { height: Theme.px(28); checked: true; text: "Make a report"; onClicked: root.action("report") } }
                        SettingRow { name: "Heard a glitch?"; note: "Marks the moment, so your report shows what happened"; words: "crackle pop"; HudButton { height: Theme.px(28); text: "Mark it"; onClicked: root.action("glitch") } }
                        SettingRow { name: "Ask, suggest, share"; note: "The Discord server"; words: "community"; HudButton { height: Theme.px(28); text: "Open Discord"; onClicked: root.action("discord") } }
                    }
                    SettingsGroup {
                        title: "Learn"
                        SettingRow { first: true; name: "Keyboard shortcuts"; words: "keys"; HudButton { height: Theme.px(28); text: "Show"; onClicked: root.action("shortcuts") } }
                        SettingRow { name: "What's new"; words: "changelog version"; HudButton { height: Theme.px(28); text: "Read"; onClicked: root.action("whatsnew") } }
                        SettingRow { name: "Set up Sluice again"; note: "The four short steps"; words: "tour first run setup wizard"; HudButton { height: Theme.px(28); text: "Start"; onClicked: root.action("firstrun") } }
                        SettingRow { name: "About Sluice"; note: "Free and open source"; words: "version licence license project github"; Row { spacing: 8; HudButton { height: Theme.px(28); text: "Project"; onClicked: root.action("project") } HudButton { height: Theme.px(28); text: "About"; onClicked: root.action("about") } } }
                    }
                }
            }
        }
    }
    Platform.FileDialog {
        id: exportDialog
        title: "Export settings"
        fileMode: Platform.FileDialog.SaveFile
        nameFilters: ["Settings (*.json)"]
        folder: "file://" + root.home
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
}
