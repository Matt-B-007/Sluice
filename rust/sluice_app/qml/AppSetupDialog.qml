// SPDX-License-Identifier: GPL-3.0-or-later
// Help › Set up your apps (0.15.0-beta.17; ui_appsetup in the Python window): what needs a look at the top, then a card per
// app with numbered steps in the app's own words and live checks that tick themselves as things come right.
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
    title: "Set up your apps"
    dialogWidth: Math.min(820, parent ? parent.width - 60 : 820)

    function start() { said = ""; refresh(); open() }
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

    Controls.ScrollView {
        width: root.availableWidth
        height: Math.min(setupColumn.implicitHeight + 4, Math.max(200, root.height - 220))
        clip: true
        Column {
            id: setupColumn
            width: root.availableWidth - 16
            spacing: 14
            Text {
                width: parent.width; wrapMode: Text.WordWrap
                text: "Most apps need nothing: Sluice: Desktop is the default output and Sluice: Mic the default microphone, and Sluice moves each app's sound onto its channel. The checks tick themselves as things come right."
                color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12)
            }
            Text { visible: root.said !== ""; text: root.said; color: Theme.live; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
            // what needs a look
            Repeater {
                model: root.page.problems || []
                Rectangle {
                    required property var modelData
                    width: parent.width; height: probCol.implicitHeight + 16
                    radius: Theme.clean ? 10 : 0
                    color: Theme.clean ? "#33ffd60a" : "#1a2a2010"
                    border.color: Theme.warn
                    RowLayout {
                        id: probCol
                        x: 10; y: 8; width: parent.width - 20
                        Column {
                            Layout.fillWidth: true
                            Text { text: modelData.title; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); font.weight: Font.DemiBold }
                            Text { text: modelData.detail; color: Theme.text2; font.family: Theme.textFamily; font.pixelSize: Theme.px(12); wrapMode: Text.WordWrap; width: parent.width }
                        }
                        HudButton { visible: !!modelData.button; text: modelData.button ? modelData.button[0] : ""; tone: Theme.warn; onClicked: root.act(modelData.button[1]) }
                    }
                }
            }
            // a card per app
            Repeater {
                model: root.page.cards || []
                Rectangle {
                    id: card
                    required property var modelData
                    width: parent.width
                    height: cardCol.implicitHeight + 24
                    radius: Theme.clean ? 12 : 0
                    color: Theme.clean ? "#22252c" : "#0f141b"
                    border.color: Theme.edge
                    Column {
                        id: cardCol
                        x: 12; y: 12; width: parent.width - 24
                        spacing: 8
                        RowLayout {
                            width: parent.width
                            Text { text: card.modelData.title; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(15); font.weight: Font.DemiBold }
                            Text {
                                text: root.mark(card.modelData.status.ok) + " " + card.modelData.status.text
                                color: root.markColor(card.modelData.status.ok); elide: Text.ElideRight
                                font.family: Theme.textFamily; font.pixelSize: Theme.px(12); Layout.fillWidth: true; horizontalAlignment: Text.AlignRight
                            }
                        }
                        SluiceSwitch {
                            width: parent.width
                            visible: card.modelData.switch !== ""
                            text: card.modelData.switch === "obs_desktop_auto"
                                  ? "OBS gets all your channels (Desktop Audio becomes everything but your mic)"
                                  : "Voice apps use Sluice: Mic (when they pick your microphone by name)"
                            checked: root.settings[card.modelData.switch] !== false
                            onToggled: root.mixer.choose_setting(card.modelData.switch, JSON.stringify(checked))
                        }
                        Steps { width: parent.width; list: card.modelData.steps }
                        Repeater { model: card.modelData.checks; CheckRow { required property var modelData; item: modelData } }
                        Repeater {
                            model: card.modelData.sections || []
                            Column {
                                id: section
                                required property var modelData
                                width: cardCol.width
                                spacing: 6
                                Text { text: section.modelData.title; color: Theme.text; font.family: Theme.textFamily; font.pixelSize: Theme.px(13); font.weight: Font.DemiBold; topPadding: 6 }
                                Text { width: parent.width; wrapMode: Text.WordWrap; text: section.modelData.intro; color: Theme.dim; font.family: Theme.textFamily; font.pixelSize: Theme.px(12) }
                                Steps { width: parent.width; list: section.modelData.steps }
                                Repeater { model: section.modelData.checks; CheckRow { required property var modelData; item: modelData } }
                            }
                        }
                    }
                }
            }
        }
    }
    buttons: [HudButton { text: "Close"; tone: Theme.listen; onClicked: root.close() }]
}
