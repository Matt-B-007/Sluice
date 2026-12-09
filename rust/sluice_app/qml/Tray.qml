// SPDX-License-Identifier: GPL-3.0-or-later
// Sluice in the system tray (ui_tray in the Python window): the logo, lit while you talk, red while your microphone is
// muted, grey while the audio is not running, with a status dot; a click shows or hides the window. Loaded at run time:
// without Qt's platform module (or a tray), Sluice runs without it.
import QtQuick
import Qt.labs.platform as Platform

Item {
    id: root
    property var window: null
    property var mixer: null
    property string state: "idle"       // idle, talking, muted, disconnected
    property string dot: ""             // "", warning, problem, update
    property string tooltip: "Sluice"
    property string dataDir: ""
    property string style: "colour"     // colour, light (for dark panels), dark (for light panels): Settings › Your desktop
    readonly property bool available: icon.available
    signal toggleWindow()
    signal openOnAir()
    signal quitSluice()
    Platform.SystemTrayIcon {
        id: icon
        visible: root.dataDir !== ""  // (once the picture is known)
        icon.source: root.dataDir ? root.dataDir + "tray/" + (root.style === "light" || root.style === "dark" ? root.style + "/" : "") + root.state + (root.dot ? "-" + root.dot : "") + ".png" : ""
        tooltip: root.tooltip
        onActivated: function(reason) {
            if (reason === Platform.SystemTrayIcon.Trigger) root.toggleWindow()
            else if (reason === Platform.SystemTrayIcon.MiddleClick && root.mixer) root.mixer.set_mic_muted(!root.mixer.mic_muted())
        }
        menu: Platform.Menu {
            Platform.MenuItem { text: root.window && root.window.visible ? "Hide Sluice" : "Show Sluice"; onTriggered: root.toggleWindow() }
            Platform.MenuItem {
                text: root.state === "muted" ? "Unmute my microphone" : "Mute my microphone"
                onTriggered: if (root.mixer) root.mixer.set_mic_muted(!root.mixer.mic_muted())
            }
            Platform.MenuItem { text: "On Air"; onTriggered: root.openOnAir() }
            Platform.MenuSeparator {}
            Platform.MenuItem { text: "Quit Sluice"; onTriggered: root.quitSluice() }
        }
    }
}
