// SPDX-License-Identifier: GPL-3.0-or-later
// A channel's card (0.16.0-beta.1): one circle with You outside and Stream inside, the chain under it when they are
// linked, and Stream's level under the circle. At rest that is all; pointed at or selected, the card also shows the dB,
// what plays here and its buttons (mute You, Link, mute Stream). A mute is always shown, in red.
// Its size comes from the window (192 × 280, or 144 × 210 in a compact window); everything inside scales with it.
import QtQuick
import Sluice

Card {
    id: root
    required property var channel
    property var levels: ({})        // the sound now: { "monitor": 0..1, "stream": 0..1 }
    property var mixer: null
    property var sourceList: []
    property var appNames: ({})
    property int number: 1
    property bool alwaysDetail: false   // (the compact window keeps the buttons showing)
    signal menuRequested(Item from)
    signal whatRequested()
    signal renameRequested()
    signal chosen()
    readonly property real s: width / 192
    // (0.16.0-beta.2) open too while the keyboard is anywhere in the card: Tab reached the circle, but its buttons and ⋯
    // showed only to the pointer, so Tab could never reach them
    readonly property bool focusInside: {
        for (var i = Window.activeFocusItem; i; i = i.parent) if (i === root) return true
        return false
    }
    readonly property bool detailed: alwaysDetail || selected || hover.hovered || focusInside
    readonly property bool youMuted: !!(channel.mutes && channel.mutes.monitor)
    readonly property bool streamMuted: !!(channel.mutes && channel.mutes.stream)
    readonly property real youDb: channel.levels && channel.levels.monitor !== undefined ? channel.levels.monitor : 0
    readonly property real streamDb: channel.levels && channel.levels.stream !== undefined ? channel.levels.stream : 0
    index: (number < 10 ? "0" : "") + number
    title: channel.label || ""
    pad: Math.round(16 * s)
    readonly property string what: {
        var parts = []
        var devices = channel.devices || [], apps = channel.apps || []
        for (var i = 0; i < devices.length; i++) {
            var named = root.sourceList.find(function(x) { return x[0] === devices[i] })
            parts.push(devices[i] === "" ? "Default mic" : named ? named[1] : devices[i])
        }
        // (0.16.0-beta.2) Steam games this computer's Steam does not know are counted once, not "A Steam game" each
        var unknown = 0
        for (var j = 0; j < apps.length; j++) {
            if (root.appNames[apps[j]]) parts.push(root.appNames[apps[j]])
            else if (apps[j].indexOf("steam:") === 0) unknown++
            else parts.push(apps[j])
        }
        if (unknown) parts.push(unknown === 1 ? "a Steam game not installed" : unknown + " Steam games not installed")
        return parts.join(" · ")
    }
    // (0.16.0-beta.4) the same at rest, short: the first and how many more ("Chrome +2"), so a card says what it holds
    // without pointing at it
    readonly property string whatShort: {
        var all = what ? what.split(" · ") : []
        return all.length === 0 ? "" : all[0] + (all.length > 1 ? " +" + (all.length - 1) : "")
    }
    HoverHandler { id: hover }
    TapHandler { onTapped: root.chosen() }
    TapHandler { acceptedButtons: Qt.LeftButton; onDoubleTapped: function(p) { if (p.position.y < 40 * root.s) root.renameRequested() } }
    Accessible.role: Accessible.Grouping
    Accessible.name: (channel.label || "") + " channel"

    Text {   // ⋯: the rest of the channel
        id: more
        visible: root.detailed
        x: root.width - width - 8 * root.s; y: 6 * root.s
        width: 28; height: 24
        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        text: "⋯"; color: moreMouse.containsMouse ? Theme.you : Theme.dim
        font.family: Theme.textFamily; font.pixelSize: Theme.px(16)
        activeFocusOnTab: true
        Accessible.role: Accessible.Button
        Accessible.name: (root.channel.label || "") + ": more"
        Keys.onSpacePressed: root.menuRequested(more)
        Keys.onReturnPressed: root.menuRequested(more)
        MouseArea { id: moreMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.menuRequested(more) }
    }
    LevelDial {
        id: dial
        objectName: "dial-" + root.channel.id      // (the drag test finds it by this)
        width: 2 * (66 * root.s + 7); height: width
        x: root.width / 2 - width / 2
        y: 48 * root.s + 68 * root.s - height / 2
        thickness: 12 * root.s
        ringGap: 5 * root.s
        numberSize: 24 * root.s
        showDb: root.detailed && root.s > 0.9
        showChain: true
        linked: !!root.channel.linked
        youDb: root.youDb
        streamDb: root.streamDb
        youMuted: root.youMuted
        streamMuted: root.streamMuted
        youLive: root.levels.monitor || 0
        streamLive: root.levels.stream || 0
        caption: root.channel.label || ""
        mixer: root.mixer
        onMoved: function(which, db) { root.chosen(); if (root.mixer) root.mixer.set_level(root.channel.id, which, db) }
    }
    // Stream's level, under the circle
    Text {
        id: streamLine
        anchors.horizontalCenter: parent.horizontalCenter
        y: dial.y + dial.height / 2 + 78 * root.s
        textFormat: Text.StyledText
        text: root.streamMuted ? "<font color='" + Theme.red + "'>Stream muted</font>"
             : "<font color='" + Theme.stream + "'>Stream " + Theme.pctNumber(dial.shownStream) + "%</font>"   // (0.16.0-beta.4: named, as on the mic card)
               + (root.detailed && root.s > 0.9 ? "<font color='" + Theme.dim + "'> · " + Theme.dbText(dial.shownStream) + "</font>" : "")
        font.family: Theme.monoFamily
        font.pixelSize: Theme.px(Math.max(9, 10 * root.s))
    }
    Text {   // what plays here (click: change it); (0.16.0-beta.4) at rest too, short
        visible: !root.alwaysDetail || root.s > 0.9   // (not in a compact window's small cards, which show their buttons)
        anchors.horizontalCenter: parent.horizontalCenter
        y: streamLine.y + 18
        width: root.width - 24
        horizontalAlignment: Text.AlignHCenter
        elide: Text.ElideRight
        text: (root.detailed ? root.what : root.whatShort) || (root.channel.id === "desktop" ? (root.detailed ? "every app on no other channel" : "every other app") : (root.detailed ? "nothing yet · add apps" : "no apps yet"))
        color: whatMouse.containsMouse ? Theme.you : Theme.dim
        font.family: Theme.textFamily; font.pixelSize: Theme.px(10)
        MouseArea { id: whatMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.whatRequested() }
        Accessible.role: Accessible.Button
        Accessible.name: (root.channel.label || "") + ": what plays here"
    }
    // the buttons: mute You, Link, mute Stream
    Row {
        visible: root.detailed
        x: root.pad; y: root.height - 40 * root.s
        spacing: 8 * root.s
        HudButton {
            width: 48 * root.s; height: 24 * root.s; fontSize: 11 * Math.max(0.85, root.s)
            text: "You"; tone: root.youMuted ? Theme.red : Theme.text; checked: root.youMuted
            onClicked: if (root.mixer) root.mixer.set_mute(root.channel.id, "monitor", !root.youMuted)
            Accessible.name: (root.channel.label || "") + ": " + (root.youMuted ? "unmute in your headphones" : "mute in your headphones")
        }
        HudButton {
            id: linkButton
            width: 32 * root.s; height: 24 * root.s
            text: ""
            checked: !!root.channel.linked
            onClicked: if (root.mixer) root.mixer.set_linked(root.channel.id, !root.channel.linked)
            Accessible.name: "Link You and Stream"
            Accessible.checkable: true
            LinkGlyph { anchors.centerIn: parent; width: 16; height: 16; linked: !!root.channel.linked; color: root.channel.linked ? Theme.bg : Theme.dim }
        }
        HudButton {
            width: 64 * root.s; height: 24 * root.s; fontSize: 11 * Math.max(0.85, root.s)
            text: "Stream"; tone: root.streamMuted ? Theme.red : Theme.text; checked: root.streamMuted
            onClicked: if (root.mixer) root.mixer.set_mute(root.channel.id, "stream", !root.streamMuted)
            Accessible.name: (root.channel.label || "") + ": " + (root.streamMuted ? "put back on the stream" : "take off the stream")
        }
    }
}
