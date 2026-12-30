// SPDX-License-Identifier: GPL-3.0-or-later
// Sluice in the system tray: the logo, its upper hook green while you talk, coral with a line through it while your
// microphone is muted, faded while the audio is not running, with a status dot; a click shows or hides the window. Loaded at
// run time: without Qt's platform module (or a tray), Sluice runs without it.
import QtQuick
import Qt.labs.platform as Platform

Item {
    id: root
    property var window: null
    property var mixer: null
    property string state: "idle"       // idle, talking, muted, disconnected
    property string dot: ""             // "", warning, problem (0.15.0-beta.29: an update shows in the window, not here)
    property string tooltip: "Sluice"
    property string dataDir: ""
    // (0.15.0-beta.29) the icon follows the desktop's theme, as the other icons on the panel do: white on a dark theme,
    // dark on a light one (it was a choice in Settings, with a colour one as well)
    SystemPalette { id: desktop; colorGroup: SystemPalette.Active }
    readonly property string style: desktop.window.hslLightness < 0.5 ? "light" : "dark"
    readonly property string iconPath: dataDir ? dataDir + "tray/" + style + "/" + state + (dot ? "-" + dot : "") + ".png" : ""
    // shown once the picture is set, a moment later: shown first, Qt warned "No Icon set" (0.15.0-beta.29)
    property bool ready: false
    onIconPathChanged: Qt.callLater(function() { root.ready = root.iconPath !== "" })
    readonly property bool available: icon.available
    // a message from the tray, for something to know while the window is hidden (0.15.0-beta.29)
    function tell(title, text) { if (icon.supportsMessages) icon.showMessage(title, text) }
    signal wanted()             // (0.16.0-beta.16: a message was clicked)
    signal toggleWindow()
    signal openOnAir()
    signal quitSluice()
    signal muteMe()             // (0.16.0-beta.12: the window does it, so it works in the demo as well)
    Platform.SystemTrayIcon {
        id: icon
        visible: root.ready
        icon.source: root.iconPath
        tooltip: root.tooltip
        onMessageClicked: root.wanted()
        onActivated: function(reason) {
            if (reason === Platform.SystemTrayIcon.Trigger) root.toggleWindow()
            else if (reason === Platform.SystemTrayIcon.MiddleClick) root.muteMe()
        }
        menu: Platform.Menu {
            Platform.MenuItem { text: root.window && root.window.visible ? "Hide Sluice" : "Show Sluice"; onTriggered: root.toggleWindow() }
            Platform.MenuItem {
                text: root.state === "muted" ? "Unmute me" : "Mute me everywhere"
                onTriggered: root.muteMe()
            }
            Platform.MenuItem { text: root.window && root.window.airState !== "" ? "On air" : "Get ready"; onTriggered: root.openOnAir() }
            Platform.MenuSeparator {}
            Platform.MenuItem { text: "Quit Sluice"; onTriggered: root.quitSluice() }
        }
    }
}
