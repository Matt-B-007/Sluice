// SPDX-License-Identifier: GPL-3.0-or-later
// The top of the window: Settings, the name and version, what the cards show, On Air and the health light.
import QtQuick
import Sluice

Item {
    id: root
    property string version: ""
    property bool demo: false
    property string show: "both"
    signal openSettings()
    signal openHelp(Item from)
    signal chooseShow(string which)
    signal openOnAir(Item from)
    signal updateClicked()
    signal openApps()
    property int appsAttention: 0   // (apps that need something: shown on Set up apps)
    property var update: ({})
    property string skipped: ""   // Settings › Updates › Skip this version
    property bool healthy: true
    property string healthText: "All good"
    implicitHeight: 40
    // a narrow window (0.15.0-beta.19: at 1000 pixels the left side ran into the right): no version number, shorter words
    readonly property bool tight: width < 1180
    Row {
        anchors.verticalCenter: parent.verticalCenter
        spacing: 8
        HudButton { text: "Settings"; onClicked: root.openSettings() }
        HudButton { id: help; text: "?"; width: 34; onClicked: root.openHelp(help); Accessible.name: "Help" }
        Item { width: 14; height: 1 }
        Text { anchors.verticalCenter: parent.verticalCenter; text: Theme.clean ? "Sluice" : "SLUICE"; color: Theme.text; font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily; font.pixelSize: Theme.px(20); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 5 }
        Text { visible: !root.tight; anchors.verticalCenter: parent.verticalCenter; text: root.version; color: Theme.dim; font.family: Theme.monoFamily; font.pixelSize: Theme.px(11)}
        HudButton { visible: root.demo; text: root.tight ? "Demo" : "Demo mode"; tone: Theme.warn }
        HudButton {
            // (Skip this version: no pill for that one, until a newer version comes or it is downloaded anyway)
            visible: root.update.state === "ready" || (root.update.state === "available" && root.update.version !== root.skipped)
            text: root.update.state === "ready" ? (root.tight ? "Restart" : "Restart to update") : (root.tight ? "Update" : "Update to " + (root.update.version || ""))
            tone: Theme.listen
            onClicked: root.updateClicked()
        }
    }
    Row {
        anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter
        spacing: 8
        Repeater {
            model: [["monitor", "Listen"], ["stream", "Broadcast"], ["both", "Both"]]
            HudButton {
                required property var modelData
                text: modelData[1]
                tone: modelData[0] === "both" ? Theme.text : Theme.mixColor(modelData[0])
                checked: root.show === modelData[0]
                onClicked: root.chooseShow(modelData[0])
            }
        }
        Item { width: 8; height: 1 }
        // (0.15.0-beta.24: Set up your apps, from the Help menu to here, with how many apps need something)
        HudButton {
            text: (root.tight ? "Apps" : "Set up apps") + (root.appsAttention > 0 ? "  " + root.appsAttention : "")
            tone: root.appsAttention > 0 ? Theme.cast : Theme.text
            onClicked: root.openApps()
            Accessible.name: "Set up your apps" + (root.appsAttention > 0 ? ", " + root.appsAttention + " need something" : "")
        }
        HudButton { id: onAir; text: "On Air"; onClicked: root.openOnAir(onAir) }
        HudButton { text: "● " + root.healthText; tone: root.healthy ? Theme.live : Theme.warn }
    }
}
