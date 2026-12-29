// SPDX-License-Identifier: GPL-3.0-or-later
// A level's number (0.16.0-beta.10): "Off" while muted. Double-click it (or press Enter on its slider) and type: 74, 74% or -6 dB.
import QtQuick
import Sluice

Item {
    id: root
    property var win: null
    property string channel: ""
    property string which: "monitor"
    property bool muted: false
    property real size: 13
    property bool percent: false
    property bool inDb: false               // (the panel's table, 0.16.0-beta.17: "−3.0 dB", and what you type is dB)
    property string caption: ""
    property bool editing: false
    objectName: "number-" + channel + "-" + which
    implicitWidth: words.implicitWidth; implicitHeight: words.implicitHeight
    Words {
        id: words
        visible: !root.editing
        anchors.centerIn: parent
        text: root.muted && !root.inDb ? "Off" : root.inDb ? Theme.dbText(root.win.levelShown(root.channel, root.which)) : Theme.pctNumber(root.win.levelShown(root.channel, root.which)) + (root.percent ? "%" : "")
        size: root.size; weight: root.percent ? 0 : 1
        color: root.muted || root.inDb ? Theme.dim : root.which === "stream" ? Theme.streamText : Theme.text
    }
    MouseArea { anchors.fill: parent; anchors.margins: -3; cursorShape: Qt.IBeamCursor; onClicked: root.win.choose(root.channel); onDoubleClicked: root.type() }
    function type() { typing.text = inDb ? Theme.dbText(root.win.levelSaved(channel, which)).replace(" dB", "") : Theme.pctNumber(root.win.levelSaved(channel, which)); editing = true; typing.selectAll(); typing.forceActiveFocus() }
    function done() { editing = false; root.forceActiveFocus() }
    function typed(text) {
        var t = text.trim().toLowerCase(), v = parseFloat(t.replace("db", "").replace("%", "").replace("−", "-"))
        // ("74" or "74%" is a percentage; "-6", "-6 dB" or "+2 dB" is in dB)
        // (in the panel "6" is dB, but nothing is louder than +12 dB: "50" there is a percentage too. It was +12 dB, all of it)
        var isDb = inDb && t.indexOf("%") < 0 && v <= Theme.maxDb || t.indexOf("db") >= 0 || t.indexOf("-") === 0 || t.indexOf("−") === 0 || t.indexOf("+") === 0
        // (the focus goes with the box: left in it, unseen, it swallowed M, B and L)
        done()
        if (!isNaN(v)) win.setLevel(channel, which, Math.max(Theme.minDb, Math.min(Theme.maxDb, isDb ? v : Theme.pctToDb(v))))
    }
    Rectangle {
        visible: root.editing
        anchors.centerIn: parent
        width: Math.max(44, root.size * 3.4); height: Math.max(22, root.size * 1.6)
        radius: 5; color: Theme.well; border.color: Theme.dim
        TextInput {
            id: typing
            anchors.fill: parent
            horizontalAlignment: TextInput.AlignHCenter; verticalAlignment: TextInput.AlignVCenter
            color: Theme.text; selectionColor: Theme.stream; clip: true
            font.family: Theme.mediumFamily; font.pixelSize: Theme.px(root.size)
            // (0.16.0-beta.2) Enter is taken here, so it does not also reach the slider, where Enter starts typing
            Keys.onReturnPressed: function(e) { e.accepted = true; root.typed(text) }
            Keys.onEnterPressed: function(e) { e.accepted = true; root.typed(text) }
            Keys.onEscapePressed: root.done()
            onActiveFocusChanged: if (!activeFocus) root.editing = false
            Accessible.name: root.caption + (root.which === "stream" ? " on your stream" : "") + ": type a percentage, or dB"
        }
    }
}
