// SPDX-License-Identifier: GPL-3.0-or-later
// First run (0.16.0-beta.1; its new look in 0.16.0-beta.10): four short steps on one card. 1 the setup check (the same as
// Settings › Check my setup); 2 your microphone and headphones, with Tune my mic; 3 your apps; 4 OBS. Nothing changes until
// you choose it. Skip setup, or the last button, and it is not shown again (Settings › Help › Set up Sluice again).
import QtQuick
import Sluice

FocusScope {
    id: root
    property var win: null
    readonly property var mixer: win.mixer
    property int step: 0
    readonly property bool narrow: width < 700
    // (for the window test) each step's content inside the card, or scrolling in it
    readonly property bool fits: page.width >= 220 && buttons.y >= page.y
    property var checks: []          // [[mark "OK" | "FAIL" | "MISS" | "--", name, words], …]
    property bool checking: false
    signal finished()
    anchors.fill: parent
    visible: false
    onVisibleChanged: if (visible) Theme.opened(root); else Theme.closed(root)
    z: 95
    function open() { step = 0; visible = true; forceActiveFocus(); runCheck() }
    function done() { visible = false; Theme.focusBack(parent); mixer.edit("mark_seen", JSON.stringify(["firstrun"])); finished() }
    Keys.onEscapePressed: done()
    function runCheck() { checking = true; checks = []; checkTimer.restart() }
    Timer {
        id: checkTimer; interval: 700
        onTriggered: {
            var raw = !root.mixer.demo ? root.mixer.cli(JSON.stringify(["--diagnose"]))
                : "OK   PipeWire: running (1.6.12)\nOK   WirePlumber: running\nOK   Microphone: Elgato Wave XLR Pro\nOK   Headphones: Sony WH-1000XM5\nOK   Sample rate: 48 kHz\n--   OBS: not running yet"
            var out = []
            raw.split("\n").forEach(function(l) {
                var m = /^(OK|FAIL|MISS|--)\s+(.*)$/.exec(l)
                if (!m) return
                var parts = m[2].split(/: (.*)/)
                out.push([m[1], parts[0], parts[1] || ""])
            })
            // (what needs doing first)
            function bad(x) { return x[0] === "FAIL" || x[0] === "MISS" }
            root.checks = out.filter(bad).concat(out.filter(function(x) { return !bad(x) }))
            root.checking = false
        }
    }
    readonly property bool allGood: checks.length > 0 && !checks.some(function(c) { return c[0] === "FAIL" || c[0] === "MISS" })
    component Title: Words { width: parent.width; wrapMode: Text.WordWrap; size: root.narrow ? 19 : 22; weight: 2 }
    component Say: Words { width: parent.width; wrapMode: Text.WordWrap; color: Theme.dim; bottomPadding: 12 }

    Rectangle { anchors.fill: parent; color: Theme.bg; MouseArea { anchors.fill: parent } }
    Rectangle {
        id: card
        anchors.centerIn: parent
        width: root.narrow ? parent.width : Math.min(860, parent.width - 40); height: root.narrow ? parent.height : Math.min(560, parent.height - 40)
        radius: root.narrow ? 0 : 14; color: Theme.sheet; border.color: root.narrow ? "transparent" : Theme.edge
        Item {   // the steps
            id: side
            visible: !root.narrow
            width: visible ? 236 : 0; height: parent.height
            Rectangle { x: 1; y: 1; width: parent.width - 1; height: parent.height - 2; radius: 13; color: Theme.panel }
            Rectangle { x: parent.width - 14; y: 1; width: 14; height: parent.height - 2; color: Theme.panel }
            Rectangle { x: parent.width; width: 1; height: parent.height; color: "#12ffffff" }
            Mark { id: logo; x: 22; y: 26; width: 28; height: 28 }
            Words { x: 60; anchors.verticalCenter: logo.verticalCenter; text: "Sluice"; size: 15; weight: 2 }
            Column {
                x: 22; y: 84
                Repeater {
                    model: ["Check", "Mic and headphones", "Your apps", "OBS"]
                    Item {
                        id: stepLine
                        required property string modelData
                        required property int index
                        width: 200; height: 42
                        Rectangle {
                            anchors.verticalCenter: parent.verticalCenter; width: 24; height: 24; radius: 7
                            color: root.step === stepLine.index ? Theme.text : root.step > stepLine.index ? "#2659d499" : "#26272b"
                            Words { visible: root.step <= stepLine.index; anchors.centerIn: parent; text: String(stepLine.index + 1); size: 12; color: root.step === stepLine.index ? Theme.ink : Theme.dim }
                            Icon { visible: root.step > stepLine.index; anchors.centerIn: parent; name: "check"; size: 14; color: Theme.green }
                        }
                        Words { x: 36; anchors.verticalCenter: parent.verticalCenter; text: stepLine.modelData; weight: root.step === stepLine.index ? 2 : 0; color: root.step === stepLine.index ? Theme.text : Theme.dim }
                    }
                }
            }
        }
        Flickable {
            id: page
            x: side.width + (root.narrow ? 20 : 38); y: root.narrow ? 22 : 34
            width: card.width - side.width - (root.narrow ? 40 : 76); height: buttons.y - y - 14
            contentHeight: steps.height; clip: contentHeight > height
            boundsBehavior: Flickable.StopAtBounds
            Rectangle { visible: page.contentHeight > page.height; x: page.width - 3; y: page.contentY + page.height * page.visibleArea.yPosition; width: 3; radius: 2; height: page.height * page.visibleArea.heightRatio; color: "#33ffffff" }
            Column {
                id: steps
                width: page.width - (page.contentHeight > page.height ? 10 : 0)
                // ------------------------------------------------------------------------------- 1 the check
                Column {
                    visible: root.step === 0; width: parent.width; spacing: 6
                    Title { text: root.checking ? "Checking this computer…" : root.allGood ? "Everything Sluice needs is here" : "Some things need a look" }
                    Say { text: "Nothing is changed yet." }
                    SettingsGroup {
                        visible: root.checks.length > 0
                        Repeater {
                            model: root.checks
                            Item {
                                id: checkRow
                                required property var modelData
                                required property int index
                                readonly property bool bad: modelData[0] === "FAIL" || modelData[0] === "MISS"
                                width: parent ? parent.width : 0; height: Math.max(42, said.height + 20)
                                Rectangle { visible: checkRow.index > 0; width: parent.width; height: 1; color: Theme.line }
                                Icon { anchors.verticalCenter: parent.verticalCenter; size: 17; name: checkRow.bad ? "circle-alert" : checkRow.modelData[0] === "OK" ? "circle-check" : "circle"; color: checkRow.bad ? Theme.yellow : checkRow.modelData[0] === "OK" ? Theme.green : Theme.dim }
                                Words { x: 28; anchors.verticalCenter: parent.verticalCenter; width: parent.width * 0.36; elide: Text.ElideRight; text: checkRow.modelData[1] }
                                Words { id: said; x: 28 + parent.width * 0.38; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x; wrapMode: Text.WordWrap; text: checkRow.modelData[2]; size: 12; color: Theme.dim }
                            }
                        }
                    }
                }
                // -------------------------------------------------------------------- 2 mic and headphones
                Column {
                    visible: root.step === 1; width: parent.width; spacing: 6
                    Title { text: "Your microphone and headphones" }
                    Say { text: "Say something. The bar should move." }
                    SettingsGroup {
                        SettingRow { isSetting: false; first: true; name: "Microphone"; DevicePick { width: Math.min(270, page.width - 40); win: root.win; kind: "input" } }
                        SettingRow { isSetting: false; name: "Headphones"; DevicePick { width: Math.min(270, page.width - 40); win: root.win; kind: "output" } }
                    }
                    Item { width: 1; height: 8 }
                    SettingsGroup {
                        Item {
                            id: voiceBox
                            width: parent ? parent.width : 0; height: 118
                            readonly property real db: root.win.levels.__in !== undefined ? root.win.levels.__in : -90
                            MeterFall { id: voiceFall; live: Math.max(0, Math.min(1, (voiceBox.db + 60) / 60)) }
                            Words { y: 14; text: "Your voice" }
                            Words { y: 14; anchors.right: parent.right; text: voiceBox.db > -45 ? "We hear you" : voiceBox.db <= -89 ? "No sound yet" : "Quiet"; color: voiceBox.db > -45 ? Theme.green : Theme.dim }
                            Rectangle { y: 41; width: parent.width; height: 16; radius: 4; color: Theme.well; border.color: "#1cffffff"; clip: true
                                Rectangle { x: 1; y: 1; width: (parent.width - 2) * voiceFall.shown; height: 14; radius: 3; color: Theme.text }
                                Row { Repeater { model: Math.max(0, Math.ceil(voiceBox.width / 9)); Item { width: 9; height: 16; Rectangle { x: 6; width: 3; height: 16; color: Theme.well } } } } }
                            Row { y: 72; spacing: 8
                                HudButton { icon: voiceBox.width < 280 ? "" : "wand-sparkles"; text: "Tune my mic"; onClicked: root.win.tuneMic() }
                                HudButton { icon: voiceBox.width < 280 ? "" : "rotate-ccw"; text: root.win.hearState === "recording" ? "Talk now…" : root.win.hearState === "playing" ? "Playing…" : "Play back 5 s"; onClicked: root.win.hearMyself() } }
                        }
                    }
                    Words { topPadding: 8; width: parent.width; wrapMode: Text.WordWrap; size: 12; color: Theme.dim; text: "Noise removal starts off. If your room has a fan, traffic or echo, Tune my mic turns it on." }
                }
                // ----------------------------------------------------------------------------- 3 your apps
                Column {
                    visible: root.step === 2; width: parent.width; spacing: 6
                    Title { text: "Your apps" }
                    Say { text: "Each app plays on a channel. What is on no channel plays on Desktop, and a new app asks you once where it belongs." }
                    SettingsGroup {
                        Repeater {
                            model: root.win.channels.filter(function(c) { return (c.devices || []).length === 0 })
                            Item {
                                id: appRow
                                required property var modelData
                                required property int index
                                width: parent ? parent.width : 0; height: 38
                                Rectangle { visible: appRow.index > 0; width: parent.width; height: 1; color: Theme.line }
                                Words { anchors.verticalCenter: parent.verticalCenter; text: appRow.modelData.label }
                                // (0.16.0-beta.2: by name; it showed "steam:1240440")
                                Words { anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; width: parent.width * 0.68; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight; color: Theme.dim
                                    text: appRow.modelData.id === "desktop" ? "Everything else" : root.win.appsOf(appRow.modelData).map(function(a) { return a.name }).join(", ") || "Nothing yet" }
                            }
                        }
                    }
                    Item { width: 1; height: 6 }
                    HudButton { text: root.win.appsAttention > 0 ? "Set up your apps (" + root.win.appsAttention + " to look at)" : "Set up your apps"; onClicked: root.win.act("apps") }
                }
                // ----------------------------------------------------------------------------------- 4 OBS
                Column {
                    visible: root.step === 3; width: parent.width; spacing: 6
                    readonly property bool up: root.win.obs.status === "connected"
                    Title { text: "OBS" }
                    // (0.16.0-beta.16) only what Sluice sees OBS record: all three were ticked as soon as OBS was connected
                    readonly property var gets: root.win.obsGets
                    readonly property bool twice: root.win.fixes.some(function(f) { return f.id === "twice" })
                    readonly property bool good: up && gets.mic === true && (gets.all || gets.some) && !twice
                    Say { text: parent.good ? "Your stream goes to OBS. There is nothing to set up." : parent.up ? "This is what OBS records right now." : "Open OBS whenever you like: Sluice finds it and connects by itself. You can go on." }
                    SettingsGroup {
                        id: obsRows
                        readonly property var col: parent
                        Repeater {
                            // [words, true: seen, false: wrong, null: not yet; its button, and what that does]
                            model: {
                                var g = obsRows.col.gets, up = obsRows.col.up, bad = root.win.obs.status === "wrong-password"
                                return [[up ? "Connected" + (root.win.obs.version ? " to OBS " + root.win.obs.version : "") : bad ? "OBS did not take the password in its own settings" : "Waiting for OBS", up ? true : bad ? false : null, bad ? "Set up OBS" : "", "obs"],
                                        g.mic === true ? ["OBS gets your mic, with its mutes", true, "", ""] : g.mic === false ? ["OBS has the wrong copy of your mic", false, "Switch it", "mic"] : [up ? "OBS has no source for your mic yet" : "Your mic in OBS", null, up ? "Show me" : "", "obs"],
                                        obsRows.col.twice ? ["OBS records something twice", false, "Show me", "apps"] : g.all ? ["OBS gets everything you play, and nothing twice", true, "", ""] : g.some ? ["OBS gets the channels that have a source there", true, "", ""] : [up ? "OBS does not record what you play yet" : "What you play, in OBS", null, up ? "Show me" : "", "obs"]]
                            }
                            Item {
                                id: obsRow
                                required property var modelData
                                required property int index
                                width: parent ? parent.width : 0; height: Math.max(42, obsWords.height + 18, obsFix.visible ? obsFix.height + 12 : 0)
                                Rectangle { visible: obsRow.index > 0; width: parent.width; height: 1; color: Theme.line }
                                Icon { anchors.verticalCenter: parent.verticalCenter; size: 17; name: obsRow.modelData[1] === true ? "circle-check" : obsRow.modelData[1] === false ? "triangle-alert" : "circle"; color: obsRow.modelData[1] === true ? Theme.green : obsRow.modelData[1] === false ? Theme.yellow : Theme.dim }
                                HudButton { id: obsFix; visible: text !== ""; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; height: Theme.px(28); text: obsRow.modelData[2]; onClicked: { if (obsRow.modelData[3] === "mic") root.win.fix({ id: "obsmic" }); else root.win.act(obsRow.modelData[3]) } }
                                Words { id: obsWords; x: 28; width: parent.width - x - (obsFix.visible ? obsFix.width + 10 : 0); wrapMode: Text.WordWrap; anchors.verticalCenter: parent.verticalCenter; text: obsRow.modelData[0] }
                            }
                        }
                    }
                }
            }
        }
        Item {
            id: buttons
            x: page.x; width: page.width; height: 32; y: card.height - height - (root.narrow ? 16 : 26)
            HudButton { x: -6; flat: true; text: "Skip setup"; onClicked: root.done(); visible: root.step < 3 }
            Row {
                anchors.right: parent.right; spacing: 10
                HudButton { visible: root.step > 0; text: "Back"; onClicked: root.step-- }
                HudButton { width: root.step === 3 ? implicitWidth : 110; text: root.step === 3 ? "Open the mixer" : "Next"; checked: true; onClicked: { if (root.step === 3) root.done(); else root.step++ } }
            }
        }
    }
}
