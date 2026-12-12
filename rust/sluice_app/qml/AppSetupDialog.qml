// SPDX-License-Identifier: GPL-3.0-or-later
// Set up your apps (0.15.0-beta.24: a list of the apps on the left, each with a tick or what needs doing, and one app's page
// on the right: its checks first, the step that is missing opened, the rest folded away. Until beta.23 it was one long
// column of every app's steps. 0.15.0-beta.17; ui_appsetup in the Python window.) The checks tick themselves as things come
// right.
import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import Sluice

SluiceDialog {
    id: root
    property var mixer: null
    property var channels: []
    property var settings: ({})
    property var page: ({ problems: [], cards: [] })
    property string said: ""
    property string chosen: ""          // the app shown on the right ("problems": what needs a look)
    property var opened: ({})           // which folded parts are open, by app and part (kept as the page refreshes)
    title: "Set up your apps"
    dialogWidth: Math.min(900, parent ? parent.width - 60 : 900)
    readonly property var cards: page.cards || []
    readonly property var problems: page.problems || []
    readonly property var current: chosen === "problems" ? null : (cards.find(function(c) { return c.key === root.chosen }) || cards[0] || null)
    function isOpen(key, fallback) { return opened[key] === undefined ? fallback : opened[key] }
    function toggle(key, fallback) { var o = JSON.parse(JSON.stringify(opened)); o[key] = !isOpen(key, fallback); opened = o }
    function anyBad(checks) { return (checks || []).some(function(c) { return c.ok === false }) }

    function start() {
        said = ""; refresh()
        // (open on what needs a look, else the first app that needs something, else the first)
        var bad = cards.find(function(c) { return c.status && c.status.ok === false })
        chosen = problems.length ? "problems" : bad ? bad.key : (cards[0] ? cards[0].key : "")
        open()
    }
    function refresh() { if (mixer) page = JSON.parse(mixer.app_setup() || '{"problems":[],"cards":[]}') }
    onVisibleChanged: if (visible) ticker.start(); else ticker.stop()
    Timer { id: ticker; interval: 1000; repeat: true; onTriggered: root.refresh() }

    // what a check's or a problem's button does
    function act(token) {
        var i = token.indexOf(":"), what = token.slice(0, i), rest = token.slice(i + 1)
        if (what === "assign") {
            var j = rest.indexOf(":")
            mixer.edit("assign_app", JSON.stringify([rest.slice(j + 1), rest.slice(0, j)]))
            said = "Done: it plays on that channel from now on."
        } else if (what === "pick") {
            pickMenu.app = rest; pickMenu.popup()
        } else if (what === "mic") {
            var skip = (settings.mic_auto_skip || []).filter(function(s) { return s !== rest })
            mixer.choose_setting("mic_auto_skip", JSON.stringify(skip))
            mixer.choose_setting("voice_mic_auto", JSON.stringify(true))
            said = "Done: Sluice points it at Sluice: Mic (it takes a moment)."
        } else if (what === "obschannel") {
            mixer.edit("give_obs_channel", "[]")
            said = "Done: OBS has a channel of its own, muted in Broadcast."
        } else if (what === "obsmute") {
            mixer.set_mute(rest, "stream", true)
            said = "Done: muted in Broadcast."
        } else if (what === "copy") {
            clip.text = rest; clip.selectAll(); clip.copy()
            said = "Copied: " + rest
        } else if (what === "obssources") {
            said = "OBS's sound sources are on the OBS channel's card."
        }
        refresh()
    }
    TextEdit { id: clip; visible: false }
    Controls.Menu {
        id: pickMenu
        property string app: ""
        Repeater {
            model: root.channels.filter(function(c) { return c.id !== "desktop" })
            Controls.MenuItem {
                required property var modelData
                text: "Put on " + modelData.label
                onTriggered: { root.mixer.edit("assign_app", JSON.stringify([pickMenu.app, modelData.id])); root.said = "Done."; root.refresh() }
            }
        }
    }

    function mark(ok) { return ok === true ? "✓" : ok === false ? "!" : "○" }
    function markColor(ok) { return ok === true ? Theme.live : ok === false ? Theme.warn : Theme.faint }

    component CheckRow: RowLayout {
        id: row
        required property var item
        width: parent ? parent.width : 0
        spacing: 8
        Text {
            text: row.item.avoid ? "⊘" : root.mark(row.item.ok)
            color: row.item.avoid ? (row.item.ok === false ? Theme.mute : Theme.dim) : root.markColor(row.item.ok)
            font.pixelSize: Theme.px(14); Layout.preferredWidth: 18
        }
        Text { text: row.item.text; color: Theme.text2; wrapMode: Text.WordWrap; Layout.fillWidth: true
               font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
        HudButton { visible: !!row.item.button; text: row.item.button ? row.item.button[0] : ""
                    onClicked: root.act(row.item.button[1]) }
    }

    component Steps: Column {
        id: stepsCol
        required property var list
        spacing: 4
        Repeater {
            model: stepsCol.list
            Text {
                required property var modelData
                required property int index
                width: stepsCol.width
                wrapMode: Text.WordWrap
                textFormat: Text.StyledText
                text: (index + 1) + ". <b>" + modelData[0] + "</b> · " + modelData[1]
                color: Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
            }
        }
    }

    // a part of a page that folds: its title, and its contents when open
    component Fold: Column {
        id: fold
        property string key: ""
        property string label: ""
        property bool startOpen: false
        default property alias body: foldBody.data
        width: parent ? parent.width : 0
        spacing: 6
        readonly property bool shown: root.isOpen(key, startOpen)
        Rectangle {
            width: parent.width; height: 34
            radius: Theme.clean ? 8 : 0
            color: foldMouse.containsMouse || activeFocus ? Qt.rgba(1, 1, 1, 0.05) : "transparent"
            activeFocusOnTab: true
            Accessible.role: Accessible.Button
            Accessible.name: (fold.shown ? "Fold " : "Open ") + fold.label
            Keys.onReturnPressed: root.toggle(fold.key, fold.startOpen)
            Keys.onSpacePressed: root.toggle(fold.key, fold.startOpen)
            Text { x: 4; anchors.verticalCenter: parent.verticalCenter; text: fold.shown ? "▾" : "›"; color: Theme.dim; font.pixelSize: Theme.px(14); width: 14 }
            Text { x: 22; anchors.verticalCenter: parent.verticalCenter; text: fold.label; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); font.weight: Font.DemiBold }
            MouseArea { id: foldMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.toggle(fold.key, fold.startOpen) }
        }
        Column { id: foldBody; visible: fold.shown; x: 22; width: parent.width - 22; spacing: 6 }
    }

    Row {
        width: root.availableWidth
        height: Math.min(540, Math.max(300, root.height - 220))
        spacing: 0
        // the apps, each with a tick or what needs doing
        Rectangle {
            width: 250; height: parent.height
            color: Theme.clean ? Qt.rgba(0, 0, 0, 0.12) : Qt.rgba(0, 0, 0, 0.25)
            radius: Theme.clean ? 10 : 0
            Column {
                x: 8; y: 8; width: parent.width - 16
                spacing: 4
                Text {
                    width: parent.width; wrapMode: Text.WordWrap; bottomPadding: 6; leftPadding: 4; rightPadding: 4
                    text: "Most apps need nothing: Sluice moves each one onto its channel."
                    color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                }
                Repeater {
                    model: (root.problems.length ? [{ key: "problems", title: "Needs a look", status: { ok: false, text: root.problems.length + (root.problems.length === 1 ? " thing" : " things") } }] : []).concat(root.cards)
                    Rectangle {
                        id: entry
                        required property var modelData
                        readonly property bool isChosen: (root.current ? root.current.key : "problems") === modelData.key
                        width: parent.width; height: 52
                        radius: Theme.clean ? 9 : 0
                        color: isChosen ? (Theme.clean ? Qt.rgba(1, 1, 1, 0.09) : Qt.rgba(Theme.accent.r, Theme.accent.g, Theme.accent.b, 0.16)) : (pick.containsMouse ? Qt.rgba(1, 1, 1, 0.04) : "transparent")
                        border.color: activeFocus ? Theme.accent : "transparent"
                        activeFocusOnTab: true
                        Accessible.role: Accessible.PageTab
                        Accessible.name: modelData.title + ": " + modelData.status.text
                        Accessible.selected: isChosen
                        Keys.onReturnPressed: root.chosen = modelData.key
                        Keys.onSpacePressed: root.chosen = modelData.key
                        Rectangle { visible: entry.isChosen && !Theme.clean; width: 3; height: parent.height; color: Theme.accent }
                        Column {
                            x: 12; anchors.verticalCenter: parent.verticalCenter; width: parent.width - 44
                            Text { width: parent.width; text: entry.modelData.title; elide: Text.ElideRight; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); font.weight: Font.DemiBold }
                            Text { width: parent.width; text: entry.modelData.status.text; elide: Text.ElideRight; color: entry.modelData.status.ok === false ? Theme.castText : Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(11) }
                        }
                        Text {
                            anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter
                            text: root.mark(entry.modelData.status.ok); color: root.markColor(entry.modelData.status.ok)
                            font.pixelSize: Theme.px(15); font.weight: Font.DemiBold
                        }
                        MouseArea { id: pick; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.chosen = entry.modelData.key }
                    }
                }
            }
        }
        // one app's page
        Controls.ScrollView {
            width: parent.width - 250; height: parent.height
            clip: true
            Column {
                id: pageCol
                x: 22; width: root.availableWidth - 250 - 44
                spacing: 12
                topPadding: 4
                Text { visible: root.said !== ""; width: parent.width; wrapMode: Text.WordWrap; text: root.said; color: Theme.live; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
                // Needs a look
                Repeater {
                    model: root.current ? [] : root.problems
                    Rectangle {
                        required property var modelData
                        width: pageCol.width; height: probCol.implicitHeight + 16
                        radius: Theme.clean ? 10 : 0
                        color: Qt.rgba(Theme.cast.r, Theme.cast.g, Theme.cast.b, 0.08)
                        border.color: Qt.rgba(Theme.cast.r, Theme.cast.g, Theme.cast.b, 0.5)
                        RowLayout {
                            id: probCol
                            x: 10; y: 8; width: parent.width - 20
                            Column {
                                Layout.fillWidth: true
                                Text { text: modelData.title; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); font.weight: Font.DemiBold; wrapMode: Text.WordWrap; width: parent.width }
                                Text { text: modelData.detail; color: Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap; width: parent.width }
                            }
                            HudButton { visible: !!modelData.button; text: modelData.button ? modelData.button[0] : ""; tone: Theme.cast; onClicked: root.act(modelData.button[1]) }
                        }
                    }
                }
                // an app
                Column {
                    visible: !!root.current
                    width: parent.width
                    spacing: 10
                    Row {
                        spacing: 10
                        Text { text: root.current ? root.current.title : ""; color: Theme.text; font.family: Theme.clean ? Theme.textFamily : Theme.hudFamily; font.pixelSize: Theme.px(18); font.weight: Font.DemiBold; font.letterSpacing: Theme.clean ? 0 : 1.5 }
                    }
                    Text {
                        width: parent.width; wrapMode: Text.WordWrap
                        text: root.current ? root.mark(root.current.status.ok) + "  " + root.current.status.text : ""
                        color: root.current ? root.markColor(root.current.status.ok) : Theme.dim
                        font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
                    }
                    SluiceSwitch {
                        width: parent.width
                        visible: !!root.current && root.current.switch !== "" && root.current.switch !== undefined
                        text: root.current && root.current.switch === "obs_desktop_auto"
                              ? "OBS gets all your channels (Desktop Audio becomes everything but your mic)"
                              : "Voice apps use Sluice: Mic (when they pick your microphone by name)"
                        checked: root.current ? root.settings[root.current.switch] !== false : false
                        onToggled: root.mixer.choose_setting(root.current.switch, JSON.stringify(checked))
                    }
                    // the checks first
                    Repeater { model: root.current ? root.current.checks : []; CheckRow { required property var modelData; item: modelData } }
                    // how to set it up: open when something is not right yet
                    Fold {
                        visible: !!root.current && (root.current.steps || []).length > 0
                        key: (root.current ? root.current.key : "") + ":steps"
                        label: "How to set it up"
                        startOpen: !!root.current && root.current.status.ok === false
                        Steps { width: parent.width; list: root.current ? root.current.steps : [] }
                    }
                    // the app's other parts (OBS: connecting, hearing its sounds): each opens when a check in it is not right
                    Repeater {
                        model: root.current ? (root.current.sections || []) : []
                        Fold {
                            id: part
                            required property var modelData
                            key: (root.current ? root.current.key : "") + ":" + modelData.title
                            label: modelData.title
                            startOpen: root.anyBad(modelData.checks)
                            Text { width: parent.width; wrapMode: Text.WordWrap; text: part.modelData.intro; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
                            Steps { width: parent.width; list: part.modelData.steps }
                            Repeater { model: part.modelData.checks; CheckRow { required property var modelData; item: modelData } }
                        }
                    }
                }
            }
        }
    }
    buttons: [HudButton { text: "Done"; tone: Theme.listen; checked: true; onClicked: root.close() }]
}
