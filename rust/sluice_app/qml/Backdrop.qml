// SPDX-License-Identifier: GPL-3.0-or-later
// The Clean look's rendered background (soft light on dark satin), sharp behind everything, and a blurred copy the
// frosted panels show through. (The blur: the same picture read very small and stretched, as the Python window does.)
import QtQuick
import Sluice

Item {
    id: root
    property string wallpaper: "aurora"
    property string picture: ""    // Settings › Background › Your picture (its file)
    readonly property string source: wallpaper === "picture" && picture !== "" ? "file://" + picture
        : Theme.dataDir + "look/background-" + (["aurora", "midnight", "graphite"].indexOf(wallpaper) >= 0 ? wallpaper : "aurora") + ".jpg"
    property alias frost: frostImage
    Rectangle { anchors.fill: parent; color: Theme.bg }
    Image {
        anchors.fill: parent
        visible: Theme.frosted
        source: Theme.frosted ? root.source : ""
        fillMode: Image.PreserveAspectCrop
        asynchronous: false
        smooth: true
    }
    Image {
        id: frostImage
        anchors.fill: parent
        visible: false
        source: Theme.frosted ? root.source : ""
        sourceSize: Qt.size(120, 75)
        fillMode: Image.PreserveAspectCrop
        smooth: true
    }
}
