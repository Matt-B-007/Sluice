// SPDX-License-Identifier: GPL-3.0-or-later
// Add a channel (0.16.0-beta.1): one sheet instead of two dialogs. A preview of the new card on the left; its name, then
// the apps and games (or microphones and inputs) it gets. Each app says whether it plays now and where it is today;
// ticking it moves it here. OBS is never moved.
import QtQuick
import QtQuick.Controls
import Sluice

FocusScope {
    id: root
    property var mixer: null
    property var channels: []
    property var appList: []        // playing now: [[key, name], …]
    property var sourceList: []     // [[PipeWire's name, the name people read], …]
    property bool inputs: false
    property var chosen: []         // keys (apps) or device names (inputs)
    property string query: ""
    property var installed: []
    anchors.fill: parent
    visible: false
    z: 100
    function open() {
        // (0.16.0-beta.2: the search box too; it kept the last search while the list showed everything)
        nameField.text = ""; chosen = []; query = ""; inputs = false; find.text = ""
        installed = mixer && !mixer.demo ? JSON.parse(mixer.installed_apps(false) || "[]")
                    : [{ key: "teamspeak", name: "TeamSpeak" }, { key: "mumble", name: "Mumble" }, { key: "steam:1086940", name: "Baldur's Gate 3" }, { key: "zoom", name: "Zoom" }, { key: "obs", name: "OBS Studio" }]
        visible = true; nameField.forceActiveFocus()
    }
    function close() { visible = false }
    Keys.onEscapePressed: close()
    function where(key, name) {
        var k = key.toLowerCase(), n = (name || "").toLowerCase()
        var c = channels.find(function(ch) { return (ch.apps || []).some(function(a) { a = a.toLowerCase(); return a === k || a === n }) })
        return c ? c.label : "Desktop"
    }
    readonly property var rows: {
        var q = query.trim().toLowerCase(), out = []
        if (inputs) {
            for (var i = 0; i < sourceList.length; i++) {
                var s = sourceList[i]
                if (!q || s[1].toLowerCase().indexOf(q) >= 0) out.push({ key: s[0], name: s[1], sub: s[0].indexOf(".monitor") >= 0 ? "what an output plays" : "microphone or input", where: "", locked: false, playing: false })
            }
            return out
        }
        var seen = {}
        function add(key, name, playing) {
            var k = key.toLowerCase()
            if (seen[k] || (q && name.toLowerCase().indexOf(q) < 0 && k.indexOf(q) < 0)) return
            seen[k] = true
            out.push({ key: key, name: name, playing: playing, where: root.where(key, name), locked: root.lockedApp(k),
                       sub: playing ? "playing now" : (key.indexOf("steam:") === 0 ? "Steam" : "") })
        }
        for (var j = 0; j < appList.length; j++) add(appList[j][0], (appList[j][1] || appList[j][0]).replace(/ — .*$/, ""), true)
        for (var m = 0; m < installed.length; m++) add(installed[m].key, installed[m].name, false)
        // (0.16.0-beta.2) a program typed by its name and Enter is listed too, ticked, so it can be seen and unticked
        for (var c = 0; c < chosen.length; c++) {
            if (seen[chosen[c].toLowerCase()]) continue
            seen[chosen[c].toLowerCase()] = true
            out.unshift({ key: chosen[c], name: chosen[c], playing: false, where: "", locked: false, sub: "added by the name it runs as" })
        }
        return out
    }
    // OBS and Sluice itself are never put on a channel here; by whole words (0.16.0-beta.2: "obs" inside a name locked
    // Obsidian too)
    function lockedApp(k) {
        return k.indexOf("sluice") === 0 || k === "obs-studio" || k === "com.obsproject.studio" || k.split(/[^a-z0-9]+/).indexOf("obs") >= 0
    }
    function toggle(key) {
        var c = chosen.slice(), i = c.indexOf(key)
        if (i >= 0) c.splice(i, 1); else c.push(key)
        chosen = c
    }
    function add() {
        var name = nameField.text.trim() || (inputs ? "Input" : "New channel")
        var id = mixer.edit("add_channel", JSON.stringify([name]))
        if (!id) return
        if (inputs) { if (chosen.length) mixer.edit("set_devices", JSON.stringify([id, chosen])) }
        else for (var i = 0; i < chosen.length; i++) mixer.edit("assign_app", JSON.stringify([chosen[i], id]))
        close()
    }
    Rectangle { anchors.fill: parent; color: "#d0070b0e"; MouseArea { anchors.fill: parent; onClicked: root.close() } }
    Rectangle {
        id: sheet
        anchors.centerIn: parent
        width: Math.min(768, root.width - 40); height: Math.min(560, root.height - 40)
        color: Theme.sheet; border.color: Theme.edge; radius: 2
        MouseArea { anchors.fill: parent }
        Text { x: 24; y: 22; text: "ADD A CHANNEL"; color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); font.letterSpacing: 3.2 }
        Text {
            anchors.right: parent.right; anchors.rightMargin: 22; y: 18
            text: "✕"; color: xMouse.containsMouse ? Theme.you : Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(15)
            MouseArea { id: xMouse; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.close() }
            Accessible.role: Accessible.Button; Accessible.name: "Close"
        }
        // the preview: the card you will get
        Card {
            id: preview
            visible: sheet.width >= 600
            x: 24; y: 64; width: 192; height: 280
            selected: true
            index: "+"; title: nameField.text || "New channel"
            LevelDial {
                width: 146; height: 146
                x: 23; y: 43
                thickness: 12; ringGap: 5; numberSize: 28
                linked: true; showChain: true; showDb: true
                youDb: 0; streamDb: 0
            }
            Text { anchors.horizontalCenter: parent.horizontalCenter; y: 194; text: "100%"; color: Theme.stream; font.family: Theme.monoFamily; font.pixelSize: Theme.px(10) }
            Text { anchors.horizontalCenter: parent.horizontalCenter; y: 214; text: root.chosen.length ? root.chosen.length + (root.inputs ? " inputs" : " apps") : "nothing yet"; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(10) }
        }
        Text { visible: preview.visible; x: 24; y: preview.y + preview.height + 14; width: 192; wrapMode: Text.WordWrap; text: "Starts at 100%, linked. You can change both after."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
        Item {
            id: form
            x: preview.visible ? preview.x + preview.width + 24 : 24
            y: 64
            width: sheet.width - x - 24
            height: sheet.height - y - 70
            Text { y: 6; text: "Name"; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
            Rectangle {
                x: 56; width: parent.width - 56; height: 30; radius: 2; color: Theme.fill
                border.color: nameField.activeFocus ? "#55d4eef6" : "transparent"
                TextInput {
                    id: nameField
                    anchors.fill: parent; anchors.leftMargin: 10; anchors.rightMargin: 10
                    verticalAlignment: TextInput.AlignVCenter; clip: true; maximumLength: 40
                    color: Theme.you; selectionColor: Theme.stream
                    font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
                    onAccepted: root.add()
                    Accessible.name: "The channel's name"
                    Text { visible: !parent.text; anchors.verticalCenter: parent.verticalCenter; text: "Voice 2, Game 2, Podcast guests…"; color: Theme.faint; font: parent.font }
                }
            }
            SegButtons {
                y: 44
                // (0.16.0-beta.2: shorter when the sheet is narrow; it ran past the edge of the smallest window)
                options: sheet.width < 480 ? [[false, "Apps"], [true, "Inputs"]] : [[false, "Apps and games"], [true, "Microphones and inputs"]]
                current: root.inputs
                onPicked: function(v) { root.inputs = v; root.chosen = [] }
            }
            Rectangle {
                y: 80; width: parent.width; height: 30; radius: 2; color: Theme.fill
                Text { x: 10; anchors.verticalCenter: parent.verticalCenter; text: "⌕"; color: Theme.dim; font.pixelSize: 14 }
                TextInput {
                    id: find
                    x: 30; width: parent.width - 40; anchors.verticalCenter: parent.verticalCenter
                    color: Theme.you; clip: true; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                    onTextChanged: root.query = text
                    onAccepted: if (!root.inputs && text.trim()) { root.toggle(text.trim().toLowerCase()); text = "" }
                    Accessible.name: "Search apps, or type a program's name"
                    Text { visible: !parent.text; text: root.inputs ? "Search inputs" : "Search apps and games, or type a program's name and press Enter"; color: Theme.faint; font: parent.font }
                }
            }
            ListView {
                id: list
                y: 118; width: parent.width; height: parent.height - y
                clip: true
                model: root.rows
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
                delegate: Item {
                    required property var modelData
                    readonly property bool on: root.chosen.indexOf(modelData.key) >= 0
                    // (0.16.0-beta.2) narrow, one line of words on the right instead of two that ran into each other
                    readonly property bool narrow: width < 460
                    width: list.width - 12; height: 36
                    opacity: modelData.locked ? 0.45 : 1
                    Rectangle { anchors.fill: parent; color: parent.on ? "#0dd4eef6" : rowMouse.containsMouse ? "#08d4eef6" : "transparent" }
                    Rectangle {
                        x: 8; anchors.verticalCenter: parent.verticalCenter
                        width: 16; height: 16; radius: 2
                        color: parent.on ? Theme.you : "transparent"; border.color: parent.on ? Theme.you : Theme.dim
                        Text { anchors.centerIn: parent; visible: parent.parent.on; text: "✓"; color: Theme.bg; font.pixelSize: 11 }
                    }
                    Text { x: 38; anchors.verticalCenter: parent.verticalCenter; width: parent.narrow ? parent.width - 38 - 118 : parent.width * 0.42; elide: Text.ElideRight; text: modelData.name; color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
                    Text { visible: !parent.narrow; x: 38 + parent.width * 0.44; anchors.verticalCenter: parent.verticalCenter; text: modelData.sub; color: modelData.playing ? Theme.stream : Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(10.5) }
                    Text { anchors.right: parent.right; anchors.rightMargin: 8; anchors.verticalCenter: parent.verticalCenter; width: parent.narrow ? 110 : implicitWidth; elide: Text.ElideRight; horizontalAlignment: Text.AlignRight
                        text: modelData.locked ? "never moved" : modelData.where ? "now on " + modelData.where : parent.narrow ? modelData.sub : ""
                        color: parent.narrow && modelData.playing && !modelData.where ? Theme.stream : Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(10.5) }
                    MouseArea { id: rowMouse; anchors.fill: parent; hoverEnabled: true; enabled: !modelData.locked; cursorShape: Qt.PointingHandCursor; onClicked: root.toggle(modelData.key) }
                    Accessible.role: Accessible.CheckBox
                    Accessible.name: modelData.name
                    Accessible.checked: on
                }
                Text { visible: list.count === 0; y: 8; text: root.inputs ? "No inputs found." : "Nothing called that. Press Enter to add it by its name."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
            }
        }
        Rectangle { y: sheet.height - 62; width: sheet.width; height: 1; color: Theme.line }
        Text {
            x: form.x; y: sheet.height - 40
            text: root.chosen.length ? root.chosen.length + " chosen" + (root.inputs ? "" : " · they move off where they are now") : ""
            color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
        }
        Row {
            anchors.right: parent.right; anchors.rightMargin: 24; y: sheet.height - 46
            spacing: 8
            HudButton { height: 28; text: "Cancel"; onClicked: root.close() }
            HudButton { height: 28; width: 120; text: "Add channel"; checked: true; onClicked: root.add() }
        }
    }
}
