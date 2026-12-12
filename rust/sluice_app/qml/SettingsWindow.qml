// SPDX-License-Identifier: GPL-3.0-or-later
// The Settings window (SettingsPlain.qml draws what is in it).
import QtQuick
import QtQuick.Controls
import QtQuick.Window
import Sluice

ApplicationWindow {
    id: root
    // Qt's own controls (lists, switches, sliders, menus) in Sluice's dark colours, in both looks
    palette.window: Theme.clean ? "#1c1e24" : "#0b0e13"
    palette.windowText: Theme.text
    palette.base: Theme.clean ? "#2a2d35" : "#111720"
    palette.alternateBase: Theme.clean ? "#30333b" : "#151c26"
    palette.text: Theme.text
    palette.button: Theme.clean ? "#30333b" : "#151c26"
    palette.buttonText: Theme.text
    palette.highlight: Theme.listen
    palette.highlightedText: "#ffffff"
    palette.mid: Theme.edgeHi
    palette.dark: Theme.edge
    palette.light: Theme.clean ? "#3a3d46" : "#1d2530"
    palette.placeholderText: Theme.dim
    property var mixer: null
    property var settings: ({})
    property var update: ({})
    property bool widgetsShown: true
    signal action(string what)
    title: "Sluice Settings"
    width: 940; height: 680   // (0.15.0-beta.24: room for the three looks' pictures side by side)
    minimumWidth: 420; minimumHeight: 360
    color: Theme.clean ? "#1c1e24" : "#0b0e13"
    property alias picture: picture
    property alias section: page.section
    // (0.15.0-beta.19: one Settings design for everyone; the KDE Kirigami version is gone, see SettingsPlain.qml)
    Rectangle {   // (the window's own picture, for snapshots)
        id: picture
        anchors.fill: parent
        color: root.color
        SettingsPlain {
            id: page
            anchors.fill: parent
            mixer: root.mixer; settings: root.settings; update: root.update; widgetsShown: root.widgetsShown
            onAction: function(what) { root.action(what) }
        }
    }
}
