// SPDX-License-Identifier: GPL-3.0-or-later
// The first-run tour (ui_tour in the Python window): three short steps, once. "Skip" or the last step marks it seen.
// (0.15.0-beta.29) Each step outlines what it is about (`targets`, from the main window) and its box sits beside it, with
// a pointer: the boxes sat in the middle of the window, over what they described.
import QtQuick
import Sluice

Rectangle {
    id: root
    property var mixer: null
    property int step: 0
    property var targets: []          // an item for each step, or null for none
    // the target's place in the tour, updated as the step changes or the window is resized
    readonly property rect spot: {
        width; height; step
        var t = targets[step]
        if (!t || !t.visible) return Qt.rect(0, 0, 0, 0)
        var p = t.mapToItem(root, 0, 0)
        return Qt.rect(p.x - 8, p.y - 8, t.width + 16, Math.min(t.height, root.height - p.y - 24) + 16)
    }
    readonly property bool pointing: spot.width > 0
    // the box goes under the target when there is room, otherwise over it
    readonly property bool below: spot.y + spot.height + box.height + 40 < height
    readonly property var steps: [
        ["Two mixes", "Every channel has a Listen dial (what you hear) and a Broadcast dial (what your stream gets). Drag a dial up or down."],
        ["Your microphone", "Its effects are the voice chain at the top. Click the big ring, or press Ctrl+M, to mute it."],
        ["Your stream", "Broadcast goes to OBS. In OBS, add “Sluice: Broadcast” as an Audio Input Capture: that is everything your audience hears."]
    ]
    color: "#b0000000"
    activeFocusOnTab: true
    focus: visible
    Keys.onEscapePressed: done()
    Keys.onRightPressed: next()
    Accessible.role: Accessible.Dialog
    Accessible.name: "Welcome to Sluice: " + steps[step][0]
    function done() { visible = false; if (mixer) mixer.edit("mark_seen", JSON.stringify(["firstrun"])) }
    function next() { if (step < steps.length - 1) step++; else done() }
    MouseArea { anchors.fill: parent }  // (nothing behind it takes clicks while it shows)
    // the outline around what this step is about
    Rectangle {
        visible: root.pointing
        x: root.spot.x; y: root.spot.y; width: root.spot.width; height: root.spot.height
        color: "transparent"
        radius: Theme.clean ? 16 : 0
        border.color: Theme.accent; border.width: 2
    }
    // the pointer, from the box to the outline
    Rectangle {
        visible: root.pointing
        width: 14; height: 14; rotation: 45
        color: box.color; border.color: box.border.color
        x: Math.max(box.x + 20, Math.min(box.x + box.width - 34, root.spot.x + root.spot.width / 2 - 7))
        y: root.below ? box.y - 7 : box.y + box.height - 7
    }
    Rectangle {
        id: box
        x: root.pointing ? Math.max(16, Math.min(root.width - width - 16, root.spot.x + root.spot.width / 2 - width / 2)) : (root.width - width) / 2
        y: !root.pointing ? (root.height - height) / 2 : root.below ? root.spot.y + root.spot.height + 14 : Math.max(16, root.spot.y - height - 14)
        width: Math.min(460, root.width - 32); height: column.implicitHeight + 44
        radius: Theme.clean ? 18 : 0
        color: Theme.clean ? "#2a2d35" : "#0e1218"
        border.color: Theme.clean ? Theme.edgeHi : Theme.accent
        Column {
            id: column
            x: 22; y: 22
            width: parent.width - 44
            spacing: 12
            Text { text: Theme.cased("Welcome to Sluice") + "  ·  " + (root.step + 1) + "/" + root.steps.length; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
            Text { text: root.steps[root.step][0]; color: Theme.text; font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily; font.pixelSize: Theme.px(20); font.weight: Font.DemiBold }
            Text { text: root.steps[root.step][1]; width: parent.width; wrapMode: Text.WordWrap; color: Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(14) }
            Row {
                anchors.right: parent.right
                spacing: 8
                HudButton { text: "Skip"; onClicked: root.done() }
                HudButton { text: root.step < root.steps.length - 1 ? "Next" : "Start"; tone: Theme.listen; onClicked: root.next() }
            }
        }
    }
}
