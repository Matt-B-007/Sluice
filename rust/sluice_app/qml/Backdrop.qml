// SPDX-License-Identifier: GPL-3.0-or-later
// The window's background in each look (0.15.0-beta.24): Console's dark field with a faint grid and light from the top,
// Clean's soft light from the top left, and Glass's picture, sharp behind everything, with a softly blurred copy (the
// frost) that the panels draw at their place. All of it is drawn once, and again only when the window's size changes.
import QtQuick
import Sluice

Item {
    id: root
    property string wallpaper: "vivid"
    property string picture: ""    // Settings › Background › Your picture (its file)
    property var mixer: null       // (for the frost: mixer.frost_picture)
    readonly property string source: wallpaper === "picture" && picture !== "" ? "file://" + picture
        : Theme.dataDir + "look/background-" + (["aurora", "vivid", "midnight", "graphite"].indexOf(wallpaper) >= 0 ? wallpaper : "aurora") + ".jpg"
    // the frost: blurred once by Qt and kept in the cache folder; how strong follows the Glass slider (radius at 480 pixels
    // wide, so 3 to 13 there is about 9 to 40 on a 1440-wide window)
    readonly property int frostRadius: Math.round(3 + Theme.glass * 10)
    readonly property string frostSource: Theme.frosted && mixer ? "file://" + mixer.frost_picture(source, frostRadius) : ""
    // the picture's own size, so the panels can find their place in it (it is shown cropped to fill the window)
    readonly property size pictureSize: Qt.size(sharp.implicitWidth, sharp.implicitHeight)
    signal changed()   // (the picture, the frost or the window's size: the panels draw again)

    Rectangle { anchors.fill: parent; color: Theme.bg }
    // The light from the top: a canvas only 96 × 60 pixels, stretched over the window, which a soft gradient allows. (A
    // canvas keeps a picture as big as itself, even hidden, and canvasSize does not change that: one the size of the
    // window cost about 5 MB, measured.)
    Canvas {
        id: lit
        width: 96; height: 60
        transform: Scale { xScale: root.width / 96; yScale: root.height / 60 }
        visible: !Theme.frosted
        smooth: true
        onPaint: {
            var g = getContext("2d"); g.reset()
            var w = 96, h = 60
            g.save(); g.scale(1, h / w)    // (the light spreads with the window: wide in a wide window)
            var c = Theme.clean ? g.createRadialGradient(w * 0.28, -w * 0.12, 0, w * 0.28, -w * 0.12, w * 0.85)
                                : g.createRadialGradient(w * 0.5, -w * 0.15, 0, w * 0.5, -w * 0.15, w * 0.7)
            c.addColorStop(0, Theme.clean ? "#272a33" : "#141d29"); c.addColorStop(1, Theme.clean ? "#141519" : "#07090c")
            g.fillStyle = c; g.fillRect(0, 0, w, w)
            g.restore()
        }
        Connections { target: Theme; function onLookChanged() { lit.requestPaint() } }
    }
    // Console's faint grid, every 24 pixels: plain lines, no picture
    Item {
        anchors.fill: parent
        visible: !Theme.frosted && !Theme.clean
        Repeater {
            model: Theme.clean ? 0 : Math.ceil(root.width / 24)
            Rectangle { required property int index; x: index * 24; width: 1; height: root.height; color: Qt.rgba(120 / 255, 160 / 255, 210 / 255, 0.03) }
        }
        Repeater {
            model: Theme.clean ? 0 : Math.ceil(root.height / 24)
            Rectangle { required property int index; y: index * 24; height: 1; width: root.width; color: Qt.rgba(120 / 255, 160 / 255, 210 / 255, 0.03) }
        }
    }
    Image {
        id: sharp
        anchors.fill: parent
        visible: Theme.frosted
        source: Theme.frosted ? root.source : ""
        fillMode: Image.PreserveAspectCrop
        asynchronous: false
        smooth: true
        onStatusChanged: if (status === Image.Ready) root.changed()
    }
    // (only for Glass, the one look whose panels show the picture: the others draw nothing from it)
    onFrostSourceChanged: if (Theme.frosted) changed()
    onWidthChanged: if (Theme.frosted) changed()
    onHeightChanged: if (Theme.frosted) changed()
}
