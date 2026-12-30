// SPDX-License-Identifier: GPL-3.0-or-later
// The mixer (0.16.0-beta.10): a strip for each channel, the microphone first and Output last. When there are more channels than
// fit, those between the two scroll sideways, so your microphone and Output are always there.
import QtQuick
import QtQuick.Controls
import Sluice

Item {
    id: root
    property var win: null
    readonly property bool low: height < 470          // (no second line under the names, no words under the mutes)
    readonly property bool narrow: width < 860        // (no scale beside the sliders)
    readonly property string micId: win.micChannel ? win.micChannel.id : ""
    readonly property var between: win.channelIds.filter(function(id) { return id !== root.micId })
    readonly property int count: between.length
    readonly property real scaleW: narrow ? 0 : 34
    readonly property real room: width - scaleW - 20
    // (0.16.0-beta.18: a line after your microphone too, as before Output)
    readonly property int micGap: micId ? 5 : 0
    readonly property int pinned: (micId ? 1 : 0) + 1
    // (as wide as fit; at least 82, then they scroll. 0.16.0-beta.17: at most 240 until then, and a big window had an empty part)
    readonly property real stripW: Math.max(82, Math.min(520, Math.floor((room - 3 - micGap) / (count + pinned))))
    // (0.16.0-beta.17) how much room a strip has, 0 to 1: the sliders thicken with it, and `full` strips have bigger names and list
    // their apps
    readonly property real roomy: Math.max(0, Math.min(1, (stripW - 120) / 100)) * Math.max(0, Math.min(1, (height - 560) / 200))
    readonly property bool full: stripW >= Theme.px(170) && height >= 760
    readonly property int appLines: full ? Math.max(1, Math.min(3, Math.max.apply(null, [1].concat(between.map(function(id) { win.settings; win.appList; return (win.stripInfo(id).names || []).length }))))) : 1
    readonly property bool scrolls: count * stripW > width - scaleW - 6 - micGap - pinned * stripW - 17 + 1
    // (for the bug report) how many of the channels between show without scrolling
    readonly property int showing: Math.min(count, Math.max(0, Math.floor((middle.width + 1) / stripW)))
    readonly property real stripsTop: head.height
    signal opened()

    Item {
        id: head
        visible: !root.low
        width: parent.width; height: root.low ? 8 : 46
        Row {
            x: 28; anchors.verticalCenter: parent.verticalCenter; spacing: 18
            Repeater {
                model: [["You", Theme.text, Theme.text], ["Stream", Theme.stream, Theme.streamText]]
                Row {
                    required property var modelData
                    spacing: 7
                    Rectangle { anchors.verticalCenter: parent.verticalCenter; width: 8; height: 8; radius: 2; color: parent.modelData[1] }
                    Words { text: parent.modelData[0]; size: 12; color: parent.modelData[2] }
                }
            }
        }
        HudButton {
            anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter
            flat: true; icon: "plus"; text: "Add channel"; tone: Theme.text2
            onClicked: root.win.addSheet.start()
        }
    }
    // the scale, beside the first strip
    Item {
        visible: !root.narrow
        x: 0; width: root.scaleW; y: root.stripsTop
        readonly property var first: micStrip.active ? micStrip.item : outStrip
        Repeater {
            model: [100, 75, 50, 25, 0]
            Words {
                required property int modelData
                readonly property real pos: modelData <= 100 ? Theme.normalAt * modelData / 100 : 1
                width: 30; horizontalAlignment: Text.AlignRight
                y: parent.first ? parent.first.laneTop + parent.first.laneHeight * (1 - pos) - height / 2 : 0
                text: modelData; size: 11; color: Theme.faint
            }
        }
    }
    Loader {
        id: micStrip
        active: root.micId !== ""
        x: root.scaleW + 6; y: root.stripsTop
        width: active ? root.stripW : 0; height: root.height - y - (root.low ? 6 : 14) - (root.scrolls ? 8 : 0)
        sourceComponent: Strip { win: root.win; channel: root.micId; small: root.low; roomy: root.roomy; full: root.full; appLines: root.appLines; onOpened: root.opened() }
    }
    Flickable {
        id: middle
        x: micStrip.x + micStrip.width + root.micGap; y: root.stripsTop
        width: Math.min(root.count * root.stripW, root.width - x - root.stripW - 17); height: (micStrip.active ? micStrip.height : outStrip.height) + (root.scrolls ? 10 : 0)
        contentWidth: root.count * root.stripW
        clip: root.scrolls
        flickableDirection: Flickable.HorizontalFlick
        boundsBehavior: Flickable.StopAtBounds
        interactive: root.scrolls
        ScrollBar.horizontal: ScrollBar { policy: root.scrolls ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff; height: 7 }
        Row {
            Repeater {
                model: root.between
                Strip {
                    required property string modelData
                    width: root.stripW; height: micStrip.active ? micStrip.height : outStrip.height
                    win: root.win; channel: modelData; small: root.low; roomy: root.roomy; full: root.full; appLines: root.appLines
                    onOpened: root.opened()
                    onActiveFocusChanged: if (activeFocus) root.show(x)
                }
            }
        }
        // (the wheel over the space around the strips scrolls them; over a slider it moves the slider)
        WheelHandler { enabled: root.scrolls; onWheel: function(e) { middle.contentX = Math.max(0, Math.min(middle.contentWidth - middle.width, middle.contentX - (e.angleDelta.y || e.angleDelta.x))) } }
    }
    // a strip out of sight comes into view when it is chosen (Tab, or the search)
    function show(at) { middle.contentX = Math.max(at + stripW - middle.width, Math.min(at, middle.contentX)) }
    function reveal(id) { var k = between.indexOf(id); if (k >= 0) show(k * stripW) }
    Rectangle { visible: root.micGap > 0; x: micStrip.x + micStrip.width + 2; y: root.stripsTop + 14; width: 1; height: outStrip.height - 28; color: "#1cffffff" }
    Rectangle { x: middle.x + middle.width + 1; y: root.stripsTop + 14; width: 1; height: outStrip.height - 28; color: "#1cffffff" }
    Strip {
        id: outStrip
        x: middle.x + middle.width + 3; y: root.stripsTop
        width: root.stripW; height: root.height - y - (root.low ? 6 : 14) - (root.scrolls ? 8 : 0)
        win: root.win; channel: "output"; small: root.low; roomy: root.roomy; full: root.full; appLines: root.appLines
        onOpened: root.opened()
    }
}
