// SPDX-License-Identifier: GPL-3.0-or-later
// Add a channel (0.16.0-beta.1; its new look in 0.16.0-beta.10): its name, then the apps and games (or microphones and inputs) it
// gets. Each app says whether it plays now and where it is today; choosing it moves it here. OBS is never moved.
import QtQuick
import QtQuick.Controls
import Sluice

SluiceDialog {
    id: root
    property var win: null
    readonly property var mixer: win.mixer
    readonly property var channels: win.channels
    readonly property var appList: win.appList        // playing now: [[key, name], …]
    readonly property var sourceList: win.sourceList  // [[PipeWire's name, the name people read], …]
    property bool inputs: false
    property var chosen: []         // keys (apps) or device names (inputs)
    property string query: ""
    property var installed: []
    title: "Add a channel"
    dialogWidth: 580
    function start() {
        // (0.16.0-beta.2: the search box too; it kept the last search while the list showed everything)
        nameField.text = ""; chosen = []; query = ""; inputs = false; find.text = ""
        installed = !mixer.demo ? JSON.parse(mixer.installed_apps(false) || "[]")
                    : [{ key: "teamspeak", name: "TeamSpeak" }, { key: "mumble", name: "Mumble" }, { key: "steam:1086940", name: "Baldur's Gate 3" }, { key: "zoom", name: "Zoom" }, { key: "obs", name: "OBS Studio" }]
        open(); nameField.start()
    }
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
                if (!q || s[1].toLowerCase().indexOf(q) >= 0) out.push({ key: s[0], name: s[1], sub: s[0].indexOf(".monitor") >= 0 ? "What an output plays" : "Microphone or input", locked: false, icon: "mic" })
            }
            return out
        }
        var seen = {}
        function add(key, name, playing) {
            var k = win.playingKey([key])
            if (seen[k] || (q && name.toLowerCase().indexOf(q) < 0 && k.indexOf(q) < 0)) return
            seen[k] = true
            var at = root.where(k, name), locked = root.lockedApp(k)
            out.push({ key: k, name: name, playing: playing, locked: locked, icon: win.dialogs.iconOf({ key: k, name: name }),
                       sub: locked ? "OBS is never moved" : (playing ? "Playing now, on " + at : at === "Desktop" ? "Plays on Desktop" : "On " + at + " now") + (at !== "Desktop" ? ", moves here" : "") })
        }
        for (var j = 0; j < appList.length; j++) add(appList[j][0], (win.appNames[win.playingKey(appList[j])] || appList[j][1] || appList[j][0]).replace(/ — .*$/, ""), true)
        for (var m = 0; m < installed.length; m++) add(installed[m].key, installed[m].name, false)
        // (0.16.0-beta.2) a program typed by its name and Enter is listed too, ticked, so it can be seen and unticked
        for (var c = 0; c < chosen.length; c++) {
            if (seen[chosen[c].toLowerCase()] || q) continue
            seen[chosen[c].toLowerCase()] = true
            out.unshift({ key: chosen[c], name: chosen[c], locked: false, icon: "app-window", sub: "Added by the name it runs as" })
        }
        return out
    }
    // OBS and Sluice itself are never put on a channel here; by whole words (0.16.0-beta.2: "obs" inside a name locked
    // Obsidian too)
    // (what the search box does with a name and Enter; a function, so the robot can do it too)
    function findText(t) { find.text = t; find.accepted() }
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
        win.tab = 0; win.choose(id)
    }
    Words { width: parent.width; wrapMode: Text.WordWrap; text: "It starts at 100% for you and your stream, moving together."; color: Theme.dim }
    TextBox { id: nameField; width: parent.width; height: Theme.px(38); maximumLength: 24; hint: "Its name: Podcast, Game 2, Guests…"; onAccepted: root.add() }
    SegButtons {
        maxWidth: root.availableWidth
        options: [[false, "Apps and games", "Apps"], [true, "Microphones and inputs", "Inputs"]]
        current: root.inputs
        onPicked: function(v) { root.inputs = v; root.chosen = [] }
    }
    TextBox {
        id: find
        width: parent.width; icon: "search"
        hint: root.inputs ? "Search inputs" : "Search, or type a program's name and press Enter"
        onTextChanged: root.query = text
        // (0.16.0-beta.12: an app or game of that name in the list is the one meant. "Baldur's Gate 3" typed was added as a
        // program of that name, which nothing is ever called; and OBS, which the list keeps out, went in.)
        onAccepted: {
            var t = text.trim().toLowerCase()
            if (root.inputs || !t || root.lockedApp(t)) return
            var hit = root.rows.find(function(r) { return !r.locked && (r.key === t || r.name.toLowerCase() === t) })
            root.toggle(hit ? hit.key : t); text = ""
        }
    }
    ListView {
        id: list
        width: parent.width; height: Math.max(110, Math.min(270, root.height - 390))
        clip: true
        model: root.rows
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: list.contentHeight > list.height ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff; width: 7 }
        delegate: Item {
            id: line
            required property var modelData
            readonly property bool on: root.chosen.indexOf(modelData.key) >= 0
            readonly property string text: modelData.name
            signal clicked()
            onClicked: root.toggle(modelData.key)
            width: list.width - 10; height: Theme.px(52)
            enabled: !modelData.locked; opacity: enabled ? 1 : 0.5
            activeFocusOnTab: true
            Keys.onSpacePressed: clicked()
            Rectangle { anchors.fill: parent; radius: 9; color: line.on ? "#10ffffff" : lineMouse.containsMouse ? Theme.hover : "transparent"; border.color: line.activeFocus ? Theme.dim : "transparent" }
            Rectangle { x: 6; anchors.verticalCenter: parent.verticalCenter; width: 34; height: 34; radius: 8; color: "#26272b"; Icon { anchors.centerIn: parent; name: line.modelData.icon; size: 17; color: "#d4d5d8" } }
            Column {
                x: 52; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 52 - 40
                Words { width: parent.width; elide: Text.ElideRight; text: line.modelData.name }
                Words { width: parent.width; elide: Text.ElideRight; text: line.modelData.sub; size: 12; color: Theme.dim }
            }
            Icon { anchors.right: parent.right; anchors.rightMargin: 10; anchors.verticalCenter: parent.verticalCenter; name: line.on ? "circle-check" : "circle"; size: 19; color: line.on ? Theme.green : Theme.faint }
            MouseArea { id: lineMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: line.clicked() }
            Accessible.role: Accessible.CheckBox
            Accessible.name: modelData.name + ", " + modelData.sub
            Accessible.checked: on
        }
        Words { visible: list.count === 0; y: 12; text: root.inputs ? "No inputs found." : "Nothing called that. Press Enter to add it by its name."; color: Theme.dim }
    }
    buttons: [
        HudButton { text: "Cancel"; onClicked: root.close() },
        HudButton { text: root.chosen.length ? "Add with " + root.chosen.length + (root.inputs ? (root.chosen.length === 1 ? " input" : " inputs") : (root.chosen.length === 1 ? " app" : " apps")) : "Add channel"; checked: true; onClicked: root.add() }
    ]
}
