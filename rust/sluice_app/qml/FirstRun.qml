// SPDX-License-Identifier: GPL-3.0-or-later
// First run (0.16.0-beta.1; the tour went): four short steps. 1 the setup check, with a radar that finds what is on this
// computer (the same check as System › Check my setup); 2 your microphone and headphones, with Tune my mic; 3 your
// apps; 4 OBS. Nothing changes until you choose it. Skip setup, or Done, and it is not shown again (System › Help ›
// Set up Sluice again brings it back).
import QtQuick
import Sluice

FocusScope {
    id: root
    property var mixer: null
    property var micChannel: null
    property var channels: []
    property var mixes: []
    property var sourceList: []
    property var sinkList: []
    property var levels: ({})
    property var obs: ({})
    property int appsAttention: 0
    property int step: 0
    readonly property bool narrow: width < 640
    // (for the window test) each step's content inside the window
    readonly property bool fits: page.contentX + 120 <= page.width
    property var appNames: ({})
    function appText(apps) {
        var parts = [], unknown = 0
        for (var i = 0; i < apps.length; i++) {
            if (appNames[apps[i]]) parts.push(appNames[apps[i]])
            else if (apps[i].indexOf("steam:") === 0) unknown++
            else parts.push(apps[i])
        }
        if (unknown) parts.push(unknown === 1 ? "a Steam game" : unknown + " Steam games")
        return parts.join(" · ")
    }
    property var checks: []          // [[mark "OK" | "FAIL" | "MISS" | "--", name, words], …]
    property bool checking: false
    property string hearState: "idle"
    signal finished()
    signal tuneRequested()
    signal appsRequested()
    signal hearRequested()
    anchors.fill: parent
    visible: false
    z: 95
    function open() { step = 0; visible = true; forceActiveFocus(); runCheck() }
    function done() { visible = false; if (mixer) mixer.edit("mark_seen", JSON.stringify(["firstrun"])); finished() }
    Keys.onEscapePressed: done()
    function runCheck() { checking = true; checks = []; checkTimer.restart() }
    Timer {
        id: checkTimer; interval: 900
        onTriggered: {
            var raw = root.mixer && !root.mixer.demo ? root.mixer.cli(JSON.stringify(["--diagnose"]))
                : "OK   PipeWire: running (1.2.7)\nOK   WirePlumber: running\nOK   Microphone: Elgato Wave XLR\nOK   Headphones: Sony WH-1000XM5\nOK   Sample rate: 48 kHz\n--   OBS: not running yet"
            var out = []
            raw.split("\n").forEach(function(l) {
                var m = /^(OK|FAIL|MISS|--)\s+(.*)$/.exec(l)
                if (!m) return
                var parts = m[2].split(/: (.*)/)
                out.push([m[1], parts[0], parts[1] || ""])
            })
            root.checks = out
            root.checking = false
        }
    }
    readonly property bool allGood: checks.length > 0 && !checks.some(function(c) { return c[0] === "FAIL" || c[0] === "MISS" })
    readonly property var monitorMix: mixes.find(function(m) { return m.id === "monitor" }) || ({})

    Rectangle { anchors.fill: parent; color: Theme.bg; MouseArea { anchors.fill: parent } }
    Item {
        id: page
        anchors.fill: parent; anchors.leftMargin: root.narrow ? 20 : 32; anchors.rightMargin: root.narrow ? 20 : 32
        // (0.16.0-beta.2) narrow, the step list and the radar step aside (the footer says which step), and each step's
        // content takes the width: in the smallest window the step list took it all and the content was off the edge
        readonly property real contentX: root.narrow ? 0 : Math.max(260, width * 0.24)
        Text { y: 19; text: "SLUICE"; color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(14); font.letterSpacing: 5.9 }
        Text {
            anchors.right: parent.right; y: 21
            text: "Skip setup"; color: skipMouse.containsMouse ? Theme.you : Theme.dim
            font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
            MouseArea { id: skipMouse; anchors.fill: parent; anchors.margins: -6; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.done() }
            Accessible.role: Accessible.Button; Accessible.name: "Skip setup"
        }
        Rectangle { y: 56; width: parent.width; height: 1; color: "#33d4eef6" }
        // the steps
        Column {
            y: 96
            visible: !root.narrow
            spacing: 26
            Repeater {
                model: ["Check", "Mic and headphones", "Your apps", "OBS"]
                Row {
                    required property string modelData
                    required property int index
                    spacing: 14
                    Rectangle {
                        width: 28; height: 28; radius: 2
                        color: root.step === index ? Theme.you : "transparent"
                        border.color: root.step >= index ? Theme.you : Theme.dim
                        Text { anchors.centerIn: parent; text: root.step > index ? "✓" : String(index + 1); color: root.step === index ? Theme.bg : (root.step > index ? Theme.you : Theme.dim); font.family: Theme.monoFamily; font.pixelSize: Theme.px(11) }
                    }
                    Text { anchors.verticalCenter: parent.verticalCenter; text: modelData.toUpperCase(); color: root.step === index ? Theme.you : Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11); font.letterSpacing: 2.4 }
                }
            }
        }
        // ------------------------------------------------------------------------------------ 1 the check
        Item {
            id: radar
            visible: root.step === 0 && !root.narrow
            x: page.contentX; y: 100
            width: Math.min(360, page.height - 190); height: width
            Repeater {
                model: 3
                Rectangle { required property int index; anchors.centerIn: parent; width: radar.width * (index + 1) / 3; height: width; radius: width / 2; color: "transparent"; border.color: "#24d4eef6" }
            }
            Canvas {
                id: sweep
                anchors.fill: parent
                visible: root.checking || !Theme.reduce
                onPaint: {
                    var g = getContext("2d"); g.reset()
                    var c = width / 2
                    var grad = g.createConicalGradient(c, c, Math.PI / 2)
                    grad.addColorStop(0, "rgba(212,238,246,0.28)"); grad.addColorStop(0.14, "rgba(212,238,246,0)"); grad.addColorStop(1, "rgba(212,238,246,0)")
                    g.fillStyle = grad; g.beginPath(); g.moveTo(c, c); g.arc(c, c, c, 0, 2 * Math.PI); g.fill()
                }
                RotationAnimation on rotation { from: 0; to: 360; duration: 5000; loops: Animation.Infinite; running: root.visible && root.step === 0 && !Theme.reduce }
            }
            Repeater {
                model: root.checks
                Item {
                    required property var modelData
                    required property int index
                    readonly property real a: (index * 73 + 20) * Math.PI / 180
                    readonly property real d: radar.width * (0.22 + 0.24 * ((index * 37) % 3) / 2)
                    readonly property color c: modelData[0] === "OK" ? Theme.you : modelData[0] === "--" ? Theme.stream : Theme.red
                    x: radar.width / 2 + d * Math.sin(a) - 4; y: radar.height / 2 - d * Math.cos(a) - 4
                    Rectangle { width: 8; height: 8; radius: 4; color: parent.c }
                    Text { x: 12; y: -4; text: parent.modelData[1]; color: parent.c; font.family: Theme.monoFamily; font.pixelSize: Theme.px(9.5) }
                }
            }
            Text { anchors.centerIn: parent; text: root.checking ? "LOOKING…" : (root.allGood ? "FOUND" : "LOOK BELOW"); color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); font.letterSpacing: 3.2 }
        }
        Column {
            visible: root.step === 0
            x: root.narrow ? 0 : radar.x + radar.width + 48; y: root.narrow ? 76 : 96
            width: page.width - x
            spacing: 6
            Text { text: root.checking ? "Checking this computer" : root.allGood ? "Everything Sluice needs is here" : "Some things need a look"; color: Theme.you; font.family: Theme.lightFamily; font.pixelSize: Theme.px(24); width: parent.width; wrapMode: Text.WordWrap }
            Text { text: "Nothing is changed yet. This takes a few seconds."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11); bottomPadding: 12 }
            Repeater {
                model: root.checks
                Item {
                    required property var modelData
                    width: parent.width; height: Math.max(30, said.height + 12)
                    Text { y: 7; width: parent.width * 0.42; elide: Text.ElideRight; text: modelData[1]; color: Theme.you; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
                    Text {
                        id: said
                        x: parent.width * 0.44; y: 7; width: parent.width * 0.5
                        wrapMode: Text.WordWrap
                        text: modelData[2]; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11)
                    }
                    Text { anchors.right: parent.right; y: 7; text: modelData[0] === "OK" ? "✓" : modelData[0] === "--" ? "…" : "✗"; color: modelData[0] === "OK" ? Theme.you : modelData[0] === "--" ? Theme.stream : Theme.red; font.family: Theme.monoFamily; font.pixelSize: Theme.px(12) }
                    Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: Theme.line }
                }
            }
            // (0.16.0-beta.2: not in a narrow window, where it ran under the Next button; the OBS step says it too)
            Text { visible: !root.checking && !root.narrow; width: parent.width; wrapMode: Text.WordWrap; topPadding: 10; text: "If OBS is closed, Sluice connects by itself when it opens. You can go on."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
        }
        // ------------------------------------------------------------------------- 2 mic and headphones
        Column {
            visible: root.step === 1
            x: page.contentX; y: root.narrow ? 76 : 96
            width: Math.min(560, page.width - x)
            spacing: 14
            Text { text: "Your microphone and headphones"; color: Theme.you; font.family: Theme.lightFamily; font.pixelSize: Theme.px(24) }
            Text { width: parent.width; wrapMode: Text.WordWrap; text: "Pick them, say something, then let Sluice tune your mic: talk for a few seconds and it sets the noise, tone and level for you. Noise removal starts off: if your room has a fan, traffic or echo, Tune my mic turns it on."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
            SettingRow {
                name: "Microphone"; controlWidth: 280
                SluiceCombo {
                    anchors.right: parent.right; width: 280; height: 26
                    model: [["", "Your default microphone"]].concat(root.sourceList.filter(function(s) { return s[0].indexOf(".monitor") < 0 }))
                    textRole: "1"
                    selected: { var d = root.micChannel ? ((root.micChannel.devices || [])[0] || "") : ""; for (var i = 0; i < model.length; i++) if (model[i][0] === d) return i; return -1 }
                    onActivated: function(i) { if (root.micChannel) root.mixer.edit("set_devices", JSON.stringify([root.micChannel.id, [model[i][0]]])) }
                    Accessible.name: "Microphone"
                }
            }
            SettingRow {
                name: "Say something"; controlWidth: 280
                Rectangle {
                    anchors.right: parent.right; width: 280; height: 6; radius: 3; color: "#1fd4eef6"
                    Rectangle { width: parent.width * Math.max(0, Math.min(1, ((root.levels.__in !== undefined ? root.levels.__in : -90) + 60) / 60)); height: 6; radius: 3; color: Theme.you }
                }
            }
            SettingRow {
                name: "Headphones"; controlWidth: 280
                SluiceCombo {
                    anchors.right: parent.right; width: 280; height: 26
                    model: [["", "Your default output"]].concat(root.sinkList)
                    textRole: "1"
                    selected: { for (var i = 0; i < model.length; i++) if (model[i][0] === (root.monitorMix.device || "")) return i; return -1 }
                    onActivated: function(i) { root.mixer.edit("set_mix_device", JSON.stringify(["monitor", model[i][0]])) }
                    Accessible.name: "Headphones"
                }
            }
            Row {
                spacing: 10
                HudButton { height: 44; width: 150; text: "Tune my mic"; sub: "talk for 10 seconds"; checked: true; onClicked: root.tuneRequested() }
                HudButton { height: 44; width: 150; text: root.hearState === "recording" ? "● Talk now…" : root.hearState === "playing" ? "▶ Playing…" : "▶ Play back 5 s"; sub: "talk, then hear it back"; onClicked: root.hearRequested() }
            }
        }
        // ---------------------------------------------------------------------------------- 3 your apps
        Column {
            visible: root.step === 2
            x: page.contentX; y: root.narrow ? 76 : 96
            width: Math.min(560, page.width - x)
            spacing: 8
            Text { text: "Your apps"; color: Theme.you; font.family: Theme.lightFamily; font.pixelSize: Theme.px(24) }
            Text { width: parent.width; wrapMode: Text.WordWrap; bottomPadding: 6; text: "Each app plays on a channel. Anything on no channel plays on Desktop, and a new app asks you once where it belongs."; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
            Repeater {
                model: root.channels.filter(function(c) { return (c.devices || []).length === 0 })
                SettingRow {
                    required property var modelData
                    name: modelData.label; controlWidth: 340
                    Text { anchors.right: parent.right; width: 340; horizontalAlignment: Text.AlignRight; elide: Text.ElideRight; // (0.16.0-beta.2: by name; it showed "steam:1240440")
                    text: (modelData.apps || []).length ? root.appText(modelData.apps) : (modelData.id === "desktop" ? "everything else" : "nothing yet"); color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
                }
            }
            Text { visible: root.appsAttention > 0; text: root.appsAttention + " need a look"; color: Theme.yellow; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); topPadding: 6 }
            HudButton { height: 28; text: "Set up your apps…"; onClicked: root.appsRequested() }
        }
        // -------------------------------------------------------------------------------------- 4 OBS
        Column {
            visible: root.step === 3
            x: page.contentX; y: root.narrow ? 76 : 96
            width: Math.min(560, page.width - x)
            spacing: 10
            Text { text: "OBS"; color: Theme.you; font.family: Theme.lightFamily; font.pixelSize: Theme.px(24) }
            Text {
                text: root.obs.status === "connected" ? "● Connected" + (root.obs.version ? " · OBS " + root.obs.version : "") : root.obs.status === "wrong-password" ? "OBS asks for its password" : "○ Waiting for OBS"
                color: root.obs.status === "connected" ? Theme.stream : Theme.dim; font.family: Theme.monoFamily; font.pixelSize: Theme.px(13)
            }
            Text {
                width: parent.width; wrapMode: Text.WordWrap
                text: root.obs.status === "connected"
                      ? "Stream always goes to OBS. Your mic and channels reach it through Sluice: Stream, and OBS's Desktop Audio becomes everything but your mic, so nothing is recorded twice."
                      : "Open OBS whenever you like: Sluice finds it and connects by itself. If OBS's WebSocket has a password, the On Air panel asks for it once (it is kept by OBS, never saved by Sluice)."
                color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
            }
        }
        // the way through
        Rectangle { y: page.height - 40; width: page.width; height: 1; color: "#22d4eef6" }
        Text { y: page.height - 28; text: "> SETUP " + (root.step + 1) + " OF 4"; color: Theme.you; font.family: Theme.monoFamily; font.pixelSize: Theme.px(11) }
        Row {
            anchors.right: parent.right; y: page.height - 88
            spacing: 8
            HudButton { visible: root.step > 0; height: 30; width: 90; text: "‹ Back"; onClicked: root.step-- }
            HudButton {
                height: 30; width: root.step === 3 ? 180 : 96
                text: root.step === 3 ? "Done · open the mixer" : "Next ›"
                checked: true
                onClicked: { if (root.step === 3) root.done(); else root.step++ }
            }
        }
    }
}
