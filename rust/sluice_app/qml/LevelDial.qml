// SPDX-License-Identifier: GPL-3.0-or-later
// A level circle (0.16.0-beta.1): the outer ring is You (what you hear), the inner ring Stream (what OBS gets, filling the
// other way). The big number is your level, its dB under it. Ways to change a level:
//   point at a ring: it lights and says which one you will move (linked: both light)
//   drag up or down: a linked channel's two levels move by the same amount; not linked, the ring you grabbed moves
//   the mouse wheel: 1% a notch (Shift: 5%); the arrow keys do the same on the focused circle
//   double-click the number and type it (74, 74%, −6 dB); double-click a ring to put it back to 100%
// While held, the circle shows its own number at once and the mixer holds the save until it is let go (see HOLD).
import QtQuick
import Sluice

Item {
    id: root
    property real youDb: 0
    property real streamDb: 0
    property bool youMuted: false
    property bool streamMuted: false
    property real youLive: 0
    property real streamLive: 0
    property bool linked: false
    property bool pair: true                 // false: one ring (You's), for a dial of one value
    property color youColor: Theme.you
    property color streamColor: Theme.stream
    property int blocks: 12
    property real thickness: 11
    property real ringGap: 5
    property real numberSize: 26
    property bool showDb: true
    property bool showChain: false
    property bool showEnds: true
    property string caption: ""
    property string centreText: ""           // instead of the number (Voice's dials: "Low", "warmer")
    property bool mutedWord: youMuted        // MUTED in the middle (the mic: only when the microphone is muted)
    property color youMuteColor: Theme.red   // (the mic's You ring, not heard by you, is dim rather than red)
    property var mixer: null
    signal moved(string which, real db)      // which: "monitor" or "stream"
    signal held(bool on)

    readonly property real outerR: Math.min(width, height) / 2 - 7
    readonly property real innerR: outerR - thickness - ringGap
    // (the drag test reads these: db, the level saved; shownDb, the level shown; heldDb, while held)
    readonly property real db: youDb
    property real heldYou: NaN
    property real heldStream: NaN
    readonly property real heldDb: heldYou
    readonly property real shownYou: !isNaN(heldYou) ? heldYou : youDb
    readonly property real shownStream: !isNaN(heldStream) ? heldStream : streamDb
    readonly property real shownDb: shownYou
    property string pointed: ""              // "monitor", "stream" or "" (the ring under the pointer)
    property bool editing: false
    property bool holding: false

    implicitWidth: 140; implicitHeight: 140
    activeFocusOnTab: true
    Accessible.role: Accessible.Dial
    Accessible.name: caption + (pair ? " levels" : " level")
    Accessible.description: (youMuted ? "muted" : Theme.levelText(shownYou)) + (pair ? ", stream " + (streamMuted ? "muted" : Theme.levelText(shownStream)) : "")

    function begin() { if (!holding) { holding = true; if (mixer) mixer.hold(true); held(true) } }
    function finish() {
        if (!holding) return
        holding = false
        if (mixer) mixer.hold(false)
        heldYou = NaN; heldStream = NaN
        held(false)
    }
    Component.onDestruction: finish()
    function clamp(db) { return Math.max(Theme.minDb, Math.min(Theme.maxDb, db)) }
    // moves one ring (and, linked, the other by as much), shown at once
    function moveTo(which, db, fromYou, fromStream) {
        begin()
        db = clamp(db)
        if (which === "monitor") {
            heldYou = db
            if (pair && linked) heldStream = clamp(fromStream + (db - fromYou))
        } else {
            heldStream = db
            if (linked) heldYou = clamp(fromYou + (db - fromStream))
        }
        moved(which, db)
    }
    function ringAt(x, y) {
        if (!pair) return "monitor"
        var d = Math.sqrt(Math.pow(x - width / 2, 2) + Math.pow(y - height / 2, 2))
        if (d < innerR - thickness - 4) return "monitor"      // the middle: your level
        return d > innerR + ringGap / 2 ? "monitor" : "stream"
    }
    function inMiddle(x, y) { return Math.sqrt(Math.pow(x - width / 2, 2) + Math.pow(y - height / 2, 2)) < (pair ? innerR - thickness - 2 : outerR - thickness - 2) }
    function stepped(fromDb, steps) {
        var pct = Math.round(Theme.dbToPct(fromDb)) + steps
        var lowest = Math.round(Theme.dbToPct(Theme.minDb + 0.001)) + 1
        var to = pct < lowest ? (steps > 0 ? Theme.pctToDb(lowest) : Theme.minDb) : Theme.pctToDb(Math.min(pct, Math.floor(Theme.dbToPct(Theme.maxDb))))
        return clamp(to)
    }

    BlockRing {
        anchors.fill: parent
        outer: root.outerR
        thickness: root.thickness
        blocks: root.blocks
        color: root.youColor
        muted: root.youMuted
        muteColor: root.youMuteColor
        live: root.youLive
        setPos: Theme.dbToPos(root.shownYou)
        ends: root.showEnds
        lit: root.pointed === "monitor" || (root.linked && root.pointed !== "")
    }
    BlockRing {
        visible: root.pair
        anchors.fill: parent
        outer: root.innerR
        thickness: root.thickness
        blocks: root.blocks
        color: root.streamColor
        reversed: true
        muted: root.streamMuted
        live: root.streamLive
        setPos: Theme.dbToPos(root.shownStream)
        ends: root.showEnds
        lit: root.pointed === "stream" || (root.linked && root.pointed !== "")
    }
    LinkGlyph {
        visible: root.showChain
        width: 18; height: 18
        x: root.width / 2 - width / 2
        y: root.height / 2 + root.outerR * 0.8 - height / 2
        linked: root.linked
        color: root.linked ? Theme.you : Theme.dim
    }
    // the middle: your level and its dB, or MUTED, or the dial's word
    Column {
        anchors.centerIn: parent
        anchors.verticalCenterOffset: root.showDb && root.centreText === "" && !root.mutedWord ? root.numberSize * 0.12 : 0
        visible: !root.editing
        spacing: 0
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.centreText === "" && !root.mutedWord
            Text { text: Theme.pctNumber(root.shownYou); color: root.youColor; font.family: Theme.lightFamily; font.pixelSize: Theme.px(root.numberSize) }
            Text { text: "%"; color: Theme.dim; font.family: Theme.lightFamily; font.pixelSize: Theme.px(root.numberSize * 0.5); anchors.baseline: parent.children[0].baseline }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.centreText !== "" || root.mutedWord
            text: root.mutedWord ? "MUTED" : root.centreText
            horizontalAlignment: Text.AlignHCenter
            color: root.mutedWord ? Theme.red : Theme.you
            font.family: root.mutedWord ? Theme.mediumFamily : Theme.lightFamily
            font.pixelSize: Theme.px(root.mutedWord ? Math.max(10, root.numberSize * 0.45) : root.numberSize * 0.55)
            font.letterSpacing: root.mutedWord ? 2.4 : 0
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.showDb && root.centreText === "" && !root.mutedWord
            text: Theme.dbText(root.shownYou)
            color: Theme.dim
            font.family: Theme.monoFamily
            font.pixelSize: Theme.px(Math.max(9, root.numberSize * 0.38))
        }
    }
    Rectangle {   // the keyboard's focus mark
        anchors.centerIn: parent
        width: 2 * root.outerR + 18; height: width; radius: width / 2
        color: "transparent"; border.color: Theme.you; border.width: 1; opacity: 0.6
        visible: root.activeFocus && root.focusByKeys
    }
    property bool focusByKeys: false
    property bool focusByMouse: false
    onActiveFocusChanged: { if (activeFocus) focusByKeys = !focusByMouse; focusByMouse = false }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        preventStealing: true
        cursorShape: Qt.SizeVerCursor
        acceptedButtons: Qt.LeftButton | Qt.RightButton
        property real startY: 0
        property string grabbed: "monitor"
        property real fromYou: 0
        property real fromStream: 0
        onPositionChanged: function(e) {
            if (!pressed) { root.pointed = root.ringAt(e.x, e.y); return }
            if (!(pressedButtons & Qt.LeftButton)) return
            var start = Theme.dbToPos(grabbed === "monitor" ? fromYou : fromStream)
            root.moveTo(grabbed, Theme.posToDb(start + (startY - e.y) / 220), fromYou, fromStream)
        }
        onExited: if (!pressed) root.pointed = ""
        onPressed: function(e) {
            root.focusByMouse = !root.activeFocus; root.forceActiveFocus(); root.focusByKeys = false
            grabbed = root.ringAt(e.x, e.y); root.pointed = grabbed
            startY = e.y; fromYou = root.youDb; fromStream = root.streamDb
            if (e.button === Qt.RightButton) root.typeLevel()
        }
        onReleased: root.finish()
        onCanceled: root.finish()
        onDoubleClicked: function(e) {
            if (e.button !== Qt.LeftButton) return
            if (root.inMiddle(e.x, e.y)) root.typeLevel()
            else { var w = root.ringAt(e.x, e.y); root.moved(w, 0) }
        }
        property real rest: 0
        property real target: NaN
        property string wheelRing: "monitor"
        onWheel: function(w) {
            w.accepted = true
            rest += w.angleDelta.y !== 0 ? w.angleDelta.y : w.pixelDelta.y * 4
            var notches = rest > 0 ? Math.floor(rest / 120) : Math.ceil(rest / 120)
            if (notches === 0) return
            rest -= notches * 120
            if (isNaN(target)) { wheelRing = root.ringAt(w.x, w.y); fromYou = root.youDb; fromStream = root.streamDb }
            var from = isNaN(target) ? (wheelRing === "monitor" ? root.youDb : root.streamDb) : target
            target = root.stepped(from, notches * ((w.modifiers & Qt.ShiftModifier) ? 5 : 1))
            settle.restart()
            root.moveTo(wheelRing, target, fromYou, fromStream)
        }
        Timer { id: settle; interval: 400; onTriggered: { root.finish(); parent.target = NaN; parent.rest = 0 } }
    }
    Keys.onPressed: function(e) {
        root.focusByKeys = true
        if (e.key === Qt.Key_Home) { root.moved("monitor", 0); e.accepted = true }
        else if ((e.key === Qt.Key_Return || e.key === Qt.Key_Enter) && !root.editing) { root.typeLevel(); e.accepted = true }
    }
    Keys.onUpPressed: function(e) { root.focusByKeys = true; root.moved("monitor", root.stepped(root.youDb, (e.modifiers & Qt.ShiftModifier) ? 5 : 1)) }
    Keys.onDownPressed: function(e) { root.focusByKeys = true; root.moved("monitor", root.stepped(root.youDb, (e.modifiers & Qt.ShiftModifier) ? -5 : -1)) }
    function typeLevel() { typing.text = Theme.pctNumber(root.youDb); root.editing = true; typing.selectAll(); typing.forceActiveFocus() }
    function typed(text) {
        var t = text.trim().toLowerCase(), v = parseFloat(t.replace("db", "").replace("%", "").replace("−", "-"))
        // ("74" or "74%" is a percentage; "-6", "-6 dB" or "+2 dB" is in dB)
        var isDb = t.indexOf("db") >= 0 || t.indexOf("-") === 0 || t.indexOf("−") === 0 || t.indexOf("+") === 0
        if (!isNaN(v)) root.moved("monitor", root.clamp(isDb ? v : Theme.pctToDb(v)))
        root.editing = false
        root.forceActiveFocus()
    }
    Rectangle {
        visible: root.editing
        anchors.centerIn: parent
        // (0.16.0-beta.2: no wider than a small circle; in the strip it covered the channel's name)
        width: Math.min(Math.max(64, root.numberSize * 3.2), Math.max(40, root.width)); height: Math.min(root.numberSize * 1.3, Math.max(22, root.height * 0.6))
        color: Theme.bg
        Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 2; color: Theme.you }
        TextInput {
            id: typing
            anchors.fill: parent
            horizontalAlignment: TextInput.AlignHCenter; verticalAlignment: TextInput.AlignVCenter
            color: Theme.you; selectionColor: Theme.stream; font.family: Theme.monoFamily; font.pixelSize: Math.min(Theme.px(Math.max(12, root.numberSize * 0.7)), parent.height * 0.75)
            // (0.16.0-beta.2) Enter is taken here, so it does not also reach the circle, where Enter starts typing: the box
            // opened again at once after a level was typed
            Keys.onReturnPressed: function(e) { e.accepted = true; root.typed(text) }
            Keys.onEnterPressed: function(e) { e.accepted = true; root.typed(text) }
            onActiveFocusChanged: if (!activeFocus) root.editing = false
            Keys.onEscapePressed: { root.editing = false; root.forceActiveFocus() }
            Accessible.name: root.caption + " level: type a percentage, or dB"
        }
    }
}
