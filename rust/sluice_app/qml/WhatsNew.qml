// SPDX-License-Identifier: GPL-3.0-or-later
// What's new in this version, once after an update, from the changelog Sluice carries. (0.16.0-beta.13: the few things you will
// notice, with air between them, and all of them behind a button; it was a page of small print.)
import QtQuick
import Sluice

SluiceDialog {
    id: root
    property var mixer: null
    property bool all: false
    readonly property string shortText: mixer ? mixer.whats_new(false) : ""
    readonly property string allText: mixer ? mixer.whats_new(true) : ""
    title: "What's new"
    dialogWidth: Math.min(all ? 680 : 560, parent ? parent.width - 40 : 560)
    function show(m) { mixer = m; all = false; if (allText !== "") open() }
    // [kind, words]: "title", "head", "point" or "words" (each a paragraph; the changelog's lines are cut at 120 letters)
    function parts(text) {
        var out = [], last = null
        text.split("\n").forEach(function(line) {
            var t = line.trim()
            if (t === "") { last = null; return }
            if (t.indexOf("## ") === 0) { out.push(["title", t.slice(3)]); last = null }
            else if (t.indexOf("- ") === 0) { last = ["point", t.slice(2)]; out.push(last) }
            else if (last) last[1] += " " + t
            else { last = [/^\*\*[^*]+\*\*$/.test(t) ? "head" : "words", t]; out.push(last); if (last[0] === "head") last = null }
        })
        return out
    }
    Column {
        width: root.availableWidth
        spacing: 9
        Repeater {
            model: root.parts(root.all ? root.allText : root.shortText)
            Item {
                id: part
                required property var modelData
                required property int index
                readonly property bool point: modelData[0] === "point"
                width: parent.width; height: words.y + words.height
                Rectangle { visible: part.point; x: 3; y: Theme.px(7); width: 4; height: 4; radius: 2; color: Theme.dim }
                Text {
                    id: words
                    x: part.point ? 18 : 0; y: part.modelData[0] === "head" && part.index > 0 ? 10 : 0; width: part.width - x
                    wrapMode: Text.WordWrap; lineHeight: 1.12
                    textFormat: Text.MarkdownText
                    text: part.modelData[1]
                    color: part.modelData[0] === "title" ? Theme.dim : Theme.text2; linkColor: Theme.streamText
                    font.family: Theme.textFamily; font.pixelSize: Theme.px(13)
                    onLinkActivated: function(link) { Qt.openUrlExternally(link) }
                }
            }
        }
    }
    buttons: [
        HudButton { visible: root.allText !== root.shortText; flat: true; text: root.all ? "The short list" : "All changes"; onClicked: root.all = !root.all },
        HudButton { text: "Close"; checked: true; onClicked: root.close() }
    ]
    onClosed: if (mixer) mixer.edit("set_notified_version", JSON.stringify([mixer.version]))
}
