// SPDX-License-Identifier: GPL-3.0-or-later
// One setting (0.16.0-beta.10): its name and a short note on the left, its control on the right; in a narrow window the control
// goes under the words. The search (Ctrl+K) finds it by its name, its note and its other `words`.
import QtQuick
import Sluice

Item {
    id: root
    property string name: ""
    property string note: ""
    property string words: ""                // other words people may search for it by
    property bool isSetting: true            // (the search lists it)
    property bool offered: true              // (0.16.0-beta.12: not one that is not there now, as Go back with nothing to go back to)
    property var toggle: null                // (its switch, which the search can flip)
    property bool first: false               // (no line above it)
    property bool lit: false                 // (the search came here)
    default property alias control: holder.data
    readonly property real wanted: holder.childrenRect.width
    readonly property bool stacked: width < wanted + 190
    width: parent ? parent.width : 300
    height: stacked && wanted > 60 ? label.height + holder.height + 26 : Math.max(Theme.px(note !== "" ? 56 : 48), label.height + 18)
    function light() { lit = true; dark.restart() }
    Timer { id: dark; interval: 2200; onTriggered: root.lit = false }
    Rectangle { anchors.fill: parent; anchors.leftMargin: -10; anchors.rightMargin: -10; anchors.topMargin: 2; anchors.bottomMargin: 2; radius: 8; color: "#ffffff"; opacity: root.lit ? 0.1 : 0; Behavior on opacity { NumberAnimation { duration: 300 } } }
    Rectangle { visible: !root.first; width: parent.width; height: 1; color: Theme.line }
    Column {
        id: label
        y: root.stacked && root.wanted > 60 ? 10 : (root.height - height) / 2
        width: root.stacked && root.wanted > 60 ? root.width : root.width - root.wanted - 16
        Words { width: parent.width; text: root.name; wrapMode: Text.WordWrap }
        Words { visible: root.note !== ""; width: parent.width; text: root.note; size: 12; color: Theme.dim; wrapMode: Text.WordWrap }
    }
    Item {
        id: holder
        readonly property bool under: root.stacked && root.wanted > 60
        x: under ? 0 : root.width - childrenRect.width
        y: under ? label.height + 18 : (root.height - height) / 2
        width: childrenRect.width; height: childrenRect.height
    }
}
