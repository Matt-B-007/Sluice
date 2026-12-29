// SPDX-License-Identifier: GPL-3.0-or-later
// One level, You's or Stream's, of a channel or of Output (0.16.0-beta.10, in place of the two-ring dial): a track with the sound
// moving in it and a handle where the level is set. Standing (`upright`) in the mixer, lying in the side panel and the
// narrow window. Ways to change it:
//   drag anywhere on it: the handle moves by as much as the pointer (it never jumps to where you pressed: you may be live)
//   the mouse wheel: 1% a notch (Shift: 5%); the arrow keys do the same on the one chosen with Tab
//   double-click: back to 100%; Enter: type a level (LevelNumber)
// Moved together, the other one follows. While it is held every place that shows this level moves with it, and the mixer
// holds the save until it is let go. The levels are Main's: levelSaved, levelShown, moveLevel and letGo.
import QtQuick
import Sluice

Item {
    id: root
    property var win: null
    property string channel: ""             // a channel's id, or "output"
    property string which: "monitor"        // "monitor" (You) or "stream"
    property bool upright: true
    property bool muted: false
    property real live: 0
    property real roomy: 0                  // (0 to 1: how thick, in a big window. 0.16.0-beta.17)
    function grown(from, to) { return Math.round((from + (to - from) * roomy) / 2) * 2 }
    property string caption: ""
    readonly property bool isStream: which === "stream"
    readonly property color ink: isStream ? Theme.stream : Theme.you
    // (the drag test and the robot read these: db, the level saved; shownDb, the level shown; heldDb, while held)
    readonly property real db: { win.settings; return win.levelSaved(channel, which) }
    readonly property real shownDb: win.levelShown(channel, which)
    readonly property real heldDb: win.heldChannel === channel ? win.heldLevels[which] : NaN
    readonly property real pos: Theme.dbToPos(shownDb)
    signal typeAsked()
    objectName: "fader-" + channel + "-" + which
    implicitWidth: upright ? grown(34, 72) : 160; implicitHeight: upright ? 300 : 22
    activeFocusOnTab: true
    Accessible.role: Accessible.Slider
    Accessible.name: caption + (isStream ? ", on your stream" : ", in your headphones")
    Accessible.description: muted ? "muted" : Theme.levelText(shownDb)
    MeterFall { id: meter; live: root.live; muted: root.muted }

    Rectangle {   // the track
        id: track
        anchors.centerIn: parent
        width: root.upright ? root.grown(12, 34) : parent.width; height: root.upright ? parent.height : 6
        radius: 3; color: Theme.well; border.color: root.activeFocus && root.focusByKeys ? Theme.text : "#1cffffff"
        Rectangle {   // up to the handle, faintly
            x: root.upright ? 1 : 0; anchors.bottom: parent.bottom
            width: root.upright ? parent.width - 2 : parent.width * root.pos
            height: root.upright ? parent.height * root.pos : parent.height
            radius: 3; color: root.ink; opacity: root.muted ? 0.08 : 0.17
        }
        Rectangle {   // the sound
            x: root.upright ? 1 : 0; anchors.bottom: parent.bottom
            width: root.upright ? parent.width - 2 : parent.width * meter.shown
            height: root.upright ? parent.height * meter.shown : parent.height
            radius: root.upright ? 2 : 3; color: root.ink
            visible: meter.shown > 0
        }
        Image {   // the gaps that make it blocks
            visible: root.upright
            x: 1; width: parent.width - 2; y: 1; height: parent.height - 2
            source: "qrc:/qt/qml/Sluice/qml/gaps.png"
            fillMode: Image.TileVertically; verticalAlignment: Image.AlignBottom
            sourceSize.width: 4; sourceSize.height: 7
        }
    }
    Rectangle {   // the handle
        readonly property bool hot: mouse.containsMouse || mouse.pressed || root.activeFocus && root.focusByKeys
        width: root.upright ? root.grown(24, 52) : 6; height: root.upright ? root.grown(6, 10) : 18
        radius: 3
        x: root.upright ? (root.width - width) / 2 : root.width * root.pos - width / 2
        y: root.upright ? root.height * (1 - root.pos) - height / 2 : (root.height - height) / 2
        color: root.muted ? Theme.faint : "#ffffff"
        border.color: hot ? "#0d0e10" : "#0d0e10"
        scale: hot ? 1.18 : 1
        Behavior on scale { enabled: !Theme.reduce; NumberAnimation { duration: 90 } }
    }
    property bool focusByKeys: false
    property bool focusByMouse: false
    onActiveFocusChanged: { focusByKeys = activeFocus && !focusByMouse; focusByMouse = false; if (activeFocus) win.choose(channel) }

    function stepped(fromDb, steps) {
        var pct = Math.round(Theme.dbToPct(fromDb)) + steps
        var lowest = Math.round(Theme.dbToPct(Theme.minDb + 0.001)) + 1
        var to = pct < lowest ? (steps > 0 ? Theme.pctToDb(lowest) : Theme.minDb) : Theme.pctToDb(Math.min(pct, Math.floor(Theme.dbToPct(Theme.maxDb))))
        return Math.max(Theme.minDb, Math.min(Theme.maxDb, to))
    }
    function finish() { if (held) { held = false; win.letGo() } }
    property bool held: false
    Component.onDestruction: finish()
    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        preventStealing: true
        cursorShape: root.upright ? Qt.SizeVerCursor : Qt.SizeHorCursor
        property real start: 0
        property real from: 0
        property bool moved: false
        onPressed: function(e) {
            root.focusByMouse = !root.activeFocus; root.forceActiveFocus(); root.focusByKeys = false
            root.win.choose(root.channel)
            start = root.upright ? e.y : e.x; from = root.db; moved = false
        }
        onPositionChanged: function(e) {
            if (!pressed) return
            var by = root.upright ? (start - e.y) / root.height : (e.x - start) / root.width
            if (!moved && Math.abs(by * (root.upright ? root.height : root.width)) < 2) return   // (a click with a shaking hand)
            moved = true; root.held = true
            root.win.moveLevel(root.channel, root.which, Theme.posToDb(Theme.dbToPos(from) + by))
        }
        onReleased: root.finish()
        onCanceled: root.finish()
        onDoubleClicked: root.win.setLevel(root.channel, root.which, 0)
        property real rest: 0
        property real target: NaN
        onWheel: function(w) {
            // (0.16.0-beta.12: lying in a list or a panel it moves only once it is chosen, as every other slider does.
            // Scrolling the channels in a narrow window turned your levels up and down on the way.)
            if (!root.upright && !root.activeFocus) { w.accepted = false; return }
            w.accepted = true
            rest += w.angleDelta.y !== 0 ? w.angleDelta.y : w.pixelDelta.y * 4
            var notches = rest > 0 ? Math.floor(rest / 120) : Math.ceil(rest / 120)
            if (notches === 0) return
            rest -= notches * 120
            target = root.stepped(isNaN(target) ? root.db : target, notches * ((w.modifiers & Qt.ShiftModifier) ? 5 : 1))
            settle.restart()
            root.held = true
            root.win.moveLevel(root.channel, root.which, target)
        }
        Timer { id: settle; interval: 400; onTriggered: { root.finish(); parent.target = NaN; parent.rest = 0 } }
    }
    Keys.onPressed: function(e) {
        root.focusByKeys = true
        var by = (e.modifiers & Qt.ShiftModifier) ? 5 : 1
        if (e.key === Qt.Key_Up || (e.key === Qt.Key_Right && !root.upright)) root.win.setLevel(root.channel, root.which, root.stepped(root.db, by))
        else if (e.key === Qt.Key_Down || (e.key === Qt.Key_Left && !root.upright)) root.win.setLevel(root.channel, root.which, root.stepped(root.db, -by))
        else if (e.key === Qt.Key_Home) root.win.setLevel(root.channel, root.which, 0)
        else if (e.key === Qt.Key_Return || e.key === Qt.Key_Enter) root.typeAsked()
        else return
        e.accepted = true
    }
}
