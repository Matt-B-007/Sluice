// SPDX-License-Identifier: GPL-3.0-or-later
// The first-run tour (ui_tour in the Python window): three short steps, once. "Skip" or the last step marks it seen.
import QtQuick
import Sluice

Rectangle {
    id: root
    property var mixer: null
    property int step: 0
    readonly property var steps: [
        ["Two mixes", "Every channel has a Listen dial (what you hear) and a Broadcast dial (what your stream gets). Drag a dial up or down."],
        ["Your microphone", "Its effects are the voice chain at the top. Click the big ring, or press Ctrl+M, to mute it."],
        ["In OBS", "Add “Sluice: Broadcast” as an audio input. Each channel is also its own input (“Sluice: Game for OBS”)."]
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
    Rectangle {
        anchors.centerIn: parent
        width: 460; height: column.implicitHeight + 44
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
