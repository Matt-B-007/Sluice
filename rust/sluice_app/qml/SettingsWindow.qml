// SPDX-License-Identifier: GPL-3.0-or-later
// The Settings window: the Kirigami version where KDE's libraries are installed, the Qt Quick Controls one otherwise.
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
    readonly property bool kirigami: kirigamiLoader.status === Loader.Ready
    title: "Sluice Settings"
    width: 680; height: 600
    color: Theme.clean ? "#1c1e24" : "#0b0e13"
    property alias picture: picture
    Rectangle {   // (the window's own picture, for snapshots)
    id: picture
    anchors.fill: parent
    color: root.color
    Loader {
        id: kirigamiLoader
        anchors.fill: parent
        active: Qt.application.arguments.indexOf("--no-kirigami") < 0
        source: "qrc:/qt/qml/Sluice/qml/SettingsKirigami.qml"
        onLoaded: {
            item.mixer = Qt.binding(function() { return root.mixer })
            item.settings = Qt.binding(function() { return root.settings })
            item.update = Qt.binding(function() { return root.update })
        }
    }
    Loader {
        anchors.fill: parent
        active: kirigamiLoader.status !== Loader.Ready && kirigamiLoader.status !== Loader.Loading
        sourceComponent: SettingsPlain { mixer: root.mixer; settings: root.settings; update: root.update }
    }
}
}
