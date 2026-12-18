// SPDX-License-Identifier: GPL-3.0-or-later
// The System tab (0.16.0-beta.1): Audio health and the setup check on the left (where the mic sits on the Mixer), and every
// setting on the right in six cards: Sound, Devices, App, Updates, Backup and Help, with a search across the top. Settings
// save as you change them. (The Settings window and the Help menu went into it.) Red only on what cannot be undone.
import QtQuick
import QtQuick.Controls
import Qt.labs.platform as Platform
import Sluice

Item {
    id: root
    property var mixer: null
    property var settings: ({})
    property var update: ({})
    property var health: ({})
    property var micChannel: null
    property var mixes: []
    property var sinkList: []
    property var sourceList: []
    property int appsOnChannels: 0
    property int appsAttention: 0
    property var obs: ({})
    property string lastCheck: ""
    property string checkSummary: ""
    property real colWidth: 384
    property real gap: 16
    signal action(string what)
    property string query: ""
    property string autostart: "off"
    function refreshAutostart() { if (mixer && !mixer.demo) autostart = mixer.autostart_state() || "off" }
    Component.onCompleted: refreshAutostart()
    onVisibleChanged: if (visible) { refreshAutostart(); backupList.refresh() }
    function set(key, value) { if (root.mixer) root.mixer.choose_setting(key, JSON.stringify(value)) }
    readonly property string home: Platform.StandardPaths.writableLocation(Platform.StandardPaths.HomeLocation).toString().replace("file://", "")
    readonly property var monitorMix: mixes.find(function(m) { return m.id === "monitor" }) || ({})

    // ------------------------------------------------------------------------------------------- Audio health
    Card {
        id: healthCard
        visible: root.colWidth >= 200        // (the strip: the status line says how the sound is)
        width: root.colWidth; height: root.height
        index: "00"; title: "Audio health"
        readonly property var h: root.health
        readonly property string state_: h.state || "ok"
        readonly property color stateColor: state_ === "bad" ? Theme.red : state_ === "crackle" ? Theme.yellow : Theme.you
        BlockRing {
            id: ring
            // (smaller in a short window, so the facts and the buttons under it fit)
            width: Math.max(110, Math.min(210, healthCard.height - 410)); height: width
            x: parent.width / 2 - width / 2; y: 44
            outer: width / 2 - 9; thickness: width / 13; blocks: 20; ends: false; immediate: true
            color: healthCard.stateColor
            live: healthCard.state_ === "ok" ? 1 : healthCard.state_ === "crackle" ? 0.6 : 0.3
            Component.onCompleted: liveChanged()
        }
        Column {
            anchors.centerIn: ring
            Text { anchors.horizontalCenter: parent.horizontalCenter; text: (healthCard.h.title && healthCard.state_ !== "ok" ? healthCard.h.title : root.lastCheck ? "All good" : "Looks good").toUpperCase(); color: healthCard.stateColor; font.family: Theme.textFamily; font.pixelSize: Theme.px(ring.width > 160 ? 16 : 12); font.letterSpacing: 3; width: ring.width - 50; horizontalAlignment: Text.AlignHCenter; wrapMode: Text.WordWrap }
            // (0.16.0-beta.4: "All good" over "not checked yet" said two things)
            Text { visible: ring.width > 160; anchors.horizontalCenter: parent.horizontalCenter; text: root.lastCheck ? "checked " + root.lastCheck : "run Check my setup"; color: Theme.dim; width: ring.width - 40; horizontalAlignment: Text.AlignHCenter; elide: Text.ElideRight; font.family: Theme.monoFamily; font.pixelSize: Theme.px(10) }
        }
        Column {
            id: facts
            x: 16; y: ring.y + ring.height + 8
            width: parent.width - 32
            Repeater {
                model: [
                    ["Delay", (healthCard.h.delay || "–") + ((root.settings.buffer_frames || 0) === 0 ? " · Auto" : ""), ""],
                    ["Quality", healthCard.h.quality || "–", ""],
                    ["Crackles", (healthCard.h.total || 0) === 0 ? "none since start" : healthCard.h.total + " since start" + (healthCard.h.last ? " · last " + healthCard.h.last : ""), healthCard.h.total ? "warn" : ""],
                    ["OBS", root.obs.status === "connected" ? "connected" + (root.obs.version ? " · OBS " + root.obs.version : "") : root.obs.status === "wrong-password" ? "needs its password" : "not connected", root.obs.status === "connected" ? "" : "dim"],
                    ["Microphone", root.micChannel ? ((root.micChannel.devices || [])[0] ? root.sourceName(root.micChannel.devices[0]) : "your default mic") : "none", ""],
                    ["Apps", root.appsOnChannels + " on channels" + (root.appsAttention ? " · " + root.appsAttention + " need a look ›" : " ›"), root.appsAttention ? "warn" : "link"]
                ]
                Item {
                    required property var modelData
                    width: facts.width; height: 27
                    Text { anchors.verticalCenter: parent.verticalCenter; text: modelData[0]; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
                    Text {
                        anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                        width: parent.width - 80; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight
                        text: modelData[1]
                        color: modelData[2] === "warn" ? Theme.yellow : modelData[2] === "dim" ? Theme.dim : Theme.you
                        font.family: Theme.monoFamily; font.pixelSize: Theme.px(11)
                    }
                    MouseArea { visible: modelData[0] === "Apps"; anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.action("apps") }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
                }
            }
        }
        // (0.16.0-beta.4) named: without words it looked like a dashed line left over
        Text {
            id: stripLabel
            visible: strip.visible
            x: 16; y: facts.y + facts.height + 12
            text: "Crackles, the last 10 minutes"
            color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(10.5)
        }
        Text {
            visible: strip.visible
            anchors.right: strip.right; y: stripLabel.y
            text: (healthCard.h.minute || 0) > 0 ? healthCard.h.minute + " in the last minute" : (healthCard.h.bars || []).some(function(n) { return n > 0 }) ? "some" : "none"
            color: (healthCard.h.bars || []).some(function(n) { return n > 0 }) ? Theme.yellow : Theme.dim
            font.family: Theme.monoFamily; font.pixelSize: Theme.px(10.5)
        }
        Row {   // the last ten minutes, one bar for each ten seconds
            id: strip
            x: 16; y: stripLabel.y + 20
            width: parent.width - 32; height: 10
            spacing: 1
            visible: healthCard.y + y + 100 < root.height
            Repeater {
                model: 60
                Rectangle {
                    required property int index
                    readonly property int n: (healthCard.h.bars || [])[index] || 0
                    width: (strip.width - 59) / 60; height: n > 0 ? strip.height : 3
                    anchors.bottom: parent ? parent.bottom : undefined
                    color: n >= 8 ? Theme.red : n > 0 ? Theme.yellow : "#1fd4eef6"
                }
            }
            Accessible.role: Accessible.StaticText
            Accessible.name: "The last ten minutes: " + (healthCard.h.minute || 0) + " crackles in the last minute"
        }
        HudButton {
            id: offerButton
            visible: !!healthCard.h.offer && healthCard.h.offer > (healthCard.h.frames || 0)
            x: 16; y: strip.y + 18; height: 24
            tone: Theme.yellow
            text: "Fewer crackles: delay " + (healthCard.h.offer_delay || "")
            onClicked: root.mixer.choose_setting("buffer_frames", JSON.stringify(healthCard.h.offer))
        }
        Flow {
            // (0.16.0-beta.4) under what it acts on, not at the foot of the card past an empty gap; at the foot only when
            // the card is short
            x: 16; width: parent.width - 32
            y: Math.min(parent.height - 16 - height,
                        (offerButton.visible ? offerButton.y + offerButton.height : strip.visible ? strip.y + strip.height : facts.y + facts.height) + 24)
            spacing: 8
            HudButton { height: 26; text: "Check my setup"; onClicked: root.action("check") }
            HudButton { height: 26; text: "I heard a glitch"; onClicked: root.action("glitch") }
            HudButton { height: 26; text: "Report a problem"; onClicked: root.action("report") }
        }
    }
    function sourceName(name) {
        for (var i = 0; i < sourceList.length; i++) if (sourceList[i][0] === name) return sourceList[i][1]
        return name
    }

    // ------------------------------------------------------------------------------------------------ settings
    Rectangle {
        id: search
        x: healthCard.visible ? root.colWidth + root.gap : 0; width: root.width - x; height: 32
        radius: 2; color: Theme.fill
        Text { x: 12; anchors.verticalCenter: parent.verticalCenter; text: "⌕"; color: Theme.dim; font.pixelSize: 14 }
        TextInput {
            id: searchField
            x: 34; width: parent.width - 46; anchors.verticalCenter: parent.verticalCenter
            color: Theme.you; selectionColor: Theme.stream; clip: true
            font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
            onTextChanged: root.query = text
            Accessible.name: "Search settings"
            Text { visible: !parent.text; text: "Search settings"; color: Theme.dim; font: parent.font }
        }
    }
    Flickable {
        id: pageScroll
        x: search.x; y: search.height + root.gap
        width: search.width; height: root.height - y
        contentHeight: Math.max(leftCol.height, rightCol.height) + 8
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        // (0.16.0-beta.4) shown whenever there is more below, as on the mixer
        ScrollBar.vertical: ScrollBar { policy: pageScroll.contentHeight > pageScroll.height + 1 ? ScrollBar.AlwaysOn : ScrollBar.AsNeeded }
        readonly property bool two: width >= 640
        readonly property real cw: two ? (width - root.gap) / 2 : width
        Column {
            id: leftCol
            width: pageScroll.cw
            spacing: root.gap
            // Sound
            SettingsCard {
                title: "Sound"; index: "01"; query: root.query
                SettingRow {
                    name: "Delay"; words: "buffer latency crackle crackling automatic"; query: root.query; controlWidth: 270
                    note: "Larger stops crackles, with a little more delay." + (delayButtons.tight ? " In milliseconds." : "")
                    SegButtons {
                        anchors.right: parent.right
                        // (0.16.0-beta.2: each with its unit; only the first said "ms")
                        id: delayButtons
                        readonly property bool tight: parent.width < 300
                        options: tight ? [[0, "Auto"], [256, "5"], [512, "11"], [1024, "21"], [2048, "43"]]
                                       : [[0, "Auto"], [256, "5 ms"], [512, "11 ms"], [1024, "21 ms"], [2048, "43 ms"]]
                        fitWidth: parent.width
                        current: root.settings.buffer_frames || 0
                        onPicked: function(v) { root.set("buffer_frames", v) }
                        Accessible.name: "Delay"
                    }
                }
                SettingRow {
                    name: "Lower music while I talk"; words: "duck ducking"; query: root.query; controlWidth: 40
                    SluiceSwitch { anchors.right: parent.right; checked: !!root.settings.duck_music; onToggled: root.set("duck_music", checked); Accessible.name: "Lower music while I talk" }
                }
                SettingRow {
                    name: "Voice apps use Sluice: Mic"; words: "discord zoom teams microphone"; query: root.query; controlWidth: 40
                    SluiceSwitch { anchors.right: parent.right; checked: root.settings.voice_mic_auto !== false; onToggled: root.set("voice_mic_auto", checked); Accessible.name: "Voice apps use Sluice: Mic" }
                }
                SettingRow {
                    name: "OBS gets all your channels"; note: "OBS's Desktop Audio becomes everything but your mic."; words: "desktop audio stream"; query: root.query; controlWidth: 40
                    SluiceSwitch { anchors.right: parent.right; checked: root.settings.obs_desktop_auto !== false; onToggled: root.set("obs_desktop_auto", checked); Accessible.name: "OBS gets all your channels" }
                }
            }
            // App
            SettingsCard {
                title: "App"; index: "03"; query: root.query
                SettingRow {
                    name: "Start Sluice when I log in"; words: "autostart login boot"; query: root.query; controlWidth: 170
                    SluiceCombo {
                        anchors.right: parent.right; width: 170; height: 24
                        model: ["No", "Yes, with its window", "Yes, in the tray"]
                        selected: Math.max(0, ["off", "window", "minimized"].indexOf(root.autostart))
                        onActivated: function(i) { if (root.mixer) root.mixer.cli(JSON.stringify(["--autostart", ["off", "window", "minimized"][i]])); root.refreshAutostart() }
                        Accessible.name: "Start Sluice when I log in"
                    }
                }
                SettingRow {
                    name: "When I close the window"; words: "tray quit"; query: root.query; controlWidth: 170
                    SluiceCombo {
                        anchors.right: parent.right; width: 170; height: 24
                        model: ["Keep running in the tray", "Quit Sluice"]
                        selected: root.settings.close_action === "quit" ? 1 : 0
                        onActivated: function(i) { root.set("close_action", i ? "quit" : "tray") }
                        Accessible.name: "When I close the window"
                    }
                }
                SettingRow {
                    name: "Text size"; words: "font bigger accessibility"; query: root.query; controlWidth: 200
                    SegButtons {
                        anchors.right: parent.right
                        options: [["normal", "Normal"], ["large", "Large"], ["larger", "Larger"]]
                        current: root.settings.text_size || "normal"
                        onPicked: function(v) { root.set("text_size", v) }
                    }
                }
                SettingRow {
                    name: "Reduce motion"; note: "The meters move less often."; words: "animation accessibility power effects"; query: root.query; controlWidth: 40
                    SluiceSwitch { anchors.right: parent.right; checked: !!root.settings.reduce_effects; onToggled: root.set("reduce_effects", checked); Accessible.name: "Reduce motion" }
                }
            }
            // Backup
            SettingsCard {
                title: "Backup"; index: "05"; query: root.query
                SettingRow {
                    name: "Save or use a file"; words: "export import backup"; query: root.query; controlWidth: 170
                    Row {
                        anchors.right: parent.right; spacing: 6
                        HudButton { height: 24; text: "Export…"; onClicked: exportDialog.open() }
                        HudButton { height: 24; text: "Import…"; onClicked: importDialog.open() }
                    }
                }
                SettingRow {
                    name: "Earlier settings"; note: "The last few, and a copy before each new version."; words: "restore backup undo go back"; query: root.query; controlWidth: 230
                    Row {
                        anchors.right: parent.right; spacing: 6
                        SluiceCombo {
                            id: backupList
                            width: 150; height: 24
                            property var items: []
                            model: items.length ? items.map(function(b) { return b.label }) : ["None yet"]
                            enabled: items.length > 0
                            Component.onCompleted: refresh()
                            function refresh() { items = root.mixer && !root.mixer.demo ? JSON.parse(root.mixer.backups() || "[]") : [] }
                            Accessible.name: "Earlier settings"
                        }
                        HudButton { height: 24; text: "Restore"; enabled: backupList.items.length > 0; onClicked: { fileNote.text = root.mixer.import_settings(backupList.items[backupList.currentIndex].path); backupList.refresh() } }
                    }
                }
                SettingRow {
                    name: "Folders"; words: "logs settings folder"; query: root.query; controlWidth: 170
                    Row {
                        anchors.right: parent.right; spacing: 6
                        HudButton { height: 24; text: "Settings"; onClicked: Qt.openUrlExternally(root.mixer.folder("settings")) }
                        HudButton { height: 24; text: "Logs"; onClicked: Qt.openUrlExternally(root.mixer.folder("logs")) }
                    }
                }
                SettingRow {
                    name: "Start over"; note: "Every setting as a fresh Sluice has it. Yours are kept as a copy."; words: "reset defaults"; query: root.query; controlWidth: 130; danger: true
                    HudButton {
                        anchors.right: parent.right; height: 24
                        text: resetAsk ? "Reset — sure?" : "Reset all…"; tone: Theme.red; checked: resetAsk
                        property bool resetAsk: false
                        // (0.16.0-beta.2) "sure?" lasts five seconds: it stayed armed, so a stray click later reset everything
                        Timer { id: resetDisarm; interval: 5000; onTriggered: parent.resetAsk = false }
                        onClicked: { if (!resetAsk) { resetAsk = true; resetDisarm.restart(); return } resetAsk = false; resetDisarm.stop(); fileNote.text = root.mixer.reset_settings(); backupList.refresh() }
                    }
                }
                SettingRow {
                    name: "Remove Sluice"; words: "uninstall delete"; query: root.query; controlWidth: 110; danger: true
                    HudButton { anchors.right: parent.right; height: 24; text: "Uninstall…"; tone: Theme.red; onClicked: root.action("uninstall") }
                }
                Text { id: fileNote; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
            }
        }
        Column {
            id: rightCol
            x: pageScroll.two ? pageScroll.cw + root.gap : 0
            y: pageScroll.two ? 0 : leftCol.height + root.gap
            width: pageScroll.cw
            spacing: root.gap
            // Devices
            SettingsCard {
                title: "Devices"; index: "02"; query: root.query
                SettingRow {
                    name: "Microphone"; words: "input mic device"; query: root.query; controlWidth: 200
                    SluiceCombo {
                        anchors.right: parent.right; width: 200; height: 24
                        model: [["", "Your default microphone"]].concat(root.sourceList.filter(function(s) { return s[0].indexOf(".monitor") < 0 }))
                        textRole: "1"
                        selected: { var d = root.micChannel ? ((root.micChannel.devices || [])[0] || "") : ""; for (var i = 0; i < model.length; i++) if (model[i][0] === d) return i; return -1 }
                        onActivated: function(i) { if (root.micChannel) root.mixer.edit("set_devices", JSON.stringify([root.micChannel.id, [model[i][0]]])) }
                        Accessible.name: "Microphone"
                    }
                }
                SettingRow {
                    name: "Headphones"; words: "output speakers device"; query: root.query; controlWidth: 200
                    SluiceCombo {
                        anchors.right: parent.right; width: 200; height: 24
                        model: [["", "Your default output"]].concat(root.sinkList)
                        textRole: "1"
                        selected: { for (var i = 0; i < model.length; i++) if (model[i][0] === (root.monitorMix.device || "")) return i; return -1 }
                        onActivated: function(i) { root.mixer.edit("set_mix_device", JSON.stringify(["monitor", model[i][0]])) }
                        Accessible.name: "Headphones"
                    }
                }
                SettingRow {
                    name: "Stream"; note: "Always goes to OBS, which Sluice connects to by itself."; words: "obs broadcast"; query: root.query; controlWidth: 150
                    Text { anchors.right: parent.right; text: root.obs.status === "connected" ? "to OBS · connected" : "to OBS · waiting"; color: root.obs.status === "connected" ? Theme.stream : Theme.dim; font.family: Theme.monoFamily; font.pixelSize: Theme.px(11) }
                }
                SettingRow {
                    name: "Look again"; note: "Devices and apps looked at again, the links made again."; words: "refresh devices apps"; query: root.query; controlWidth: 100
                    HudButton { anchors.right: parent.right; height: 24; text: "Refresh"; onClicked: root.mixer.refresh_audio() }
                }
            }
            // Updates
            SettingsCard {
                title: "Updates"; index: "04"; query: root.query
                Text { width: parent.width; wrapMode: Text.WordWrap; text: root.update.message || ("This is Sluice " + (root.mixer ? root.mixer.version : "") + "."); color: Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); visible: root.query === "" }
                Flow {
                    width: parent.width; spacing: 6
                    visible: root.query === ""
                    HudButton {
                        height: 24
                        text: root.update.state === "checking" ? "Checking…" : root.update.state === "downloading" ? "Downloading…" : "Check now"
                        enabled: root.update.state !== "checking" && root.update.state !== "downloading"
                        onClicked: root.mixer.check_for_update(false)
                    }
                    HudButton { height: 24; visible: root.update.state === "available" && !!root.update.can_install; text: "Download " + (root.update.version || ""); onClicked: root.mixer.check_for_update(true) }
                    HudButton { height: 24; visible: root.update.state === "ready"; text: "Restart now"; checked: true; onClicked: root.mixer.restart() }
                    HudButton { height: 24; visible: root.update.state === "available" && root.update.version !== (root.settings.skipped_version || ""); text: "Skip this version"; onClicked: root.set("skipped_version", root.update.version || "") }
                    HudButton { height: 24; visible: !!root.update.previous; text: "Go back to " + (root.update.previous || ""); onClicked: goBackNote.text = root.mixer.go_back() }
                }
                Text { id: goBackNote; visible: text !== ""; width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
                SettingRow {
                    name: "Updates"; words: "automatic daily check version"; query: root.query; controlWidth: 190
                    SluiceCombo {
                        anchors.right: parent.right; width: 190; height: 24
                        model: ["Only when I check", "Tell me when there is one", "Put them in by themselves"]
                        selected: root.settings.auto_update ? 2 : root.settings.check_daily ? 1 : 0
                        onActivated: function(i) { root.set("check_daily", i > 0); root.set("auto_update", i === 2) }
                        Accessible.name: "Updates"
                    }
                }
                SettingRow {
                    name: "Channel"; note: "Beta gets test versions first."; words: "beta stable"; query: root.query; controlWidth: 130
                    SegButtons {
                        anchors.right: parent.right
                        options: [["stable", "Stable"], ["beta", "Beta"]]
                        current: root.settings.update_channel === "beta" ? "beta" : "stable"
                        onPicked: function(v) { root.set("update_channel", v) }
                    }
                }
            }
            // Help
            SettingsCard {
                title: "Help"; index: "06"; query: root.query
                SettingRow {
                    name: "Keyboard shortcuts"; words: "keys"; query: root.query; controlWidth: 60
                    HudButton { anchors.right: parent.right; height: 24; text: "F1"; onClicked: root.action("shortcuts") }
                }
                SettingRow {
                    name: "Set up Sluice again"; note: "The first-run steps: the check, your mic and headphones, apps, OBS."; words: "tour first run setup wizard"; query: root.query; controlWidth: 70
                    HudButton { anchors.right: parent.right; height: 24; text: "Start"; onClicked: root.action("firstrun") }
                }
                SettingRow {
                    name: "What's new"; words: "changelog version"; query: root.query; controlWidth: 70
                    HudButton { anchors.right: parent.right; height: 24; text: "Read"; onClicked: root.action("whatsnew") }
                }
                SettingRow {
                    name: "Ask, suggest, share"; words: "discord community"; query: root.query; controlWidth: 90
                    HudButton { anchors.right: parent.right; height: 24; text: "Discord ↗"; onClicked: root.action("discord") }
                }
                SettingRow {
                    name: "About Sluice"; note: "Free software (GPL-3.0-or-later)."; words: "version licence license project github"; query: root.query; controlWidth: 150
                    Row {
                        anchors.right: parent.right; spacing: 6
                        HudButton { height: 24; text: "Project ↗"; onClicked: root.action("project") }
                        HudButton { height: 24; text: "About"; onClicked: root.action("about") }
                    }
                }
            }
        }
        Text {
            // (0.16.0-beta.2) a QML list of children has no .some(): every key typed into the search threw an error, and this
            // never showed
            function anyShown(list) { for (var i = 0; i < list.length; i++) if (list[i].visible && list[i].height > 0) return true; return false }
            visible: root.query.trim() !== "" && !anyShown(leftCol.children) && !anyShown(rightCol.children)
            text: "Nothing called that. Try another word."
            color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
        }
    }
    Platform.FileDialog {
        id: exportDialog
        title: "Export settings"
        fileMode: Platform.FileDialog.SaveFile
        nameFilters: ["Settings (*.json)"]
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
    // "more below": while settings are hidden under the bottom edge (0.16.0-beta.4: Backup and Help were cut off with
    // nothing to say so)
    Rectangle {
        visible: pageScroll.contentHeight > pageScroll.height + 1 && pageScroll.contentY + pageScroll.height < pageScroll.contentHeight - 4
        x: pageScroll.x; width: pageScroll.width - 12; height: 26
        y: pageScroll.y + pageScroll.height - height
        gradient: Gradient {
            GradientStop { position: 0; color: "transparent" }
            GradientStop { position: 1; color: Theme.bg }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter; anchors.bottom: parent.bottom; anchors.bottomMargin: 2
            text: "more below ⌄"; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(10.5)
        }
    }
}
