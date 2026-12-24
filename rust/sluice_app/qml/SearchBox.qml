// SPDX-License-Identifier: GPL-3.0-or-later
// The search (Ctrl+K, 0.16.0-beta.10): type a few letters; it finds things to do, channels and settings. Up and Down choose, Enter
// does it, Escape closes it.
import QtQuick
import Sluice

FocusScope {
    id: root
    property var win: null
    anchors.fill: parent
    visible: false
    z: 110
    property string query: ""
    property int at: 0
    property var all: []
    function open() { all = win.searchable(); field.text = ""; at = 0; visible = true; field.input.forceActiveFocus() }
    function close() { visible = false; parent.forceActiveFocus() }
    function refresh() { all = win.searchable() }
    readonly property var heads: ({ "do": "Do something", "channel": "Channels", "setting": "Settings" })
    // [{kind, icon, title, sub, words, keys, run, state}, …] that fit, the best first within each kind
    readonly property var hits: {
        var q = query.trim().toLowerCase().split(/\s+/).filter(function(w) { return w })
        var out = []
        var kinds = ["do", "channel", "setting"]
        for (var k = 0; k < kinds.length; k++) {
            var found = []
            for (var i = 0; i < all.length; i++) {
                var e = all[i]
                if (e.kind !== kinds[k] || (!q.length && !e.first)) continue
                var t = e.title.toLowerCase(), rest = t + " " + (e.sub || "").toLowerCase() + " " + (e.words || "").toLowerCase()
                if (!q.every(function(w) { return rest.indexOf(w) >= 0 })) continue
                // (a word of its name that starts so, before one in the middle or in its other words)
                var score = q.reduce(function(n, w) { return n + (t.indexOf(w) === 0 ? 0 : (" " + t).indexOf(" " + w) >= 0 ? 1 : t.indexOf(w) >= 0 ? 3 : 5) }, 0)
                found.push([score, i, e])
            }
            found.sort(function(a, b) { return a[0] - b[0] || a[1] - b[1] })
            found.slice(0, kinds[k] === "channel" ? 4 : 6).forEach(function(f, n) { var e = Object.assign({}, f[2]); e.head = n === 0 ? heads[e.kind] : ""; out.push(e) })
        }
        return out
    }
    onHitsChanged: at = Math.max(0, Math.min(at, hits.length - 1))
    function go(i) { var e = hits[i]; if (!e) return; if (!e.stays) close(); e.run(); if (e.stays) refresh() }
    Keys.onEscapePressed: close()
    Rectangle { anchors.fill: parent; color: Theme.shade; MouseArea { anchors.fill: parent; onClicked: root.close() } }
    Rectangle {
        id: sheet
        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.max(12, Math.min(92, root.height * 0.12))
        width: Math.min(620, root.width - 24); height: Math.min(root.height - y - 16, 58 + (list.contentHeight || 70) + 10 + foot.height)
        radius: 14; color: Theme.sheet; border.color: Theme.edge
        MouseArea { anchors.fill: parent }
        TextBox {
            id: field
            x: 6; y: 5; width: parent.width - 12; height: 48
            size: 16; icon: "search"; hint: "Mute, a channel, a setting…"
            color: "transparent"; border.color: "transparent"
            onTextChanged: { root.query = text; root.at = 0 }
            onAccepted: root.go(root.at)
            Keys.onDownPressed: { root.at = Math.min(root.hits.length - 1, root.at + 1); list.positionViewAtIndex(root.at, ListView.Contain) }
            Keys.onUpPressed: { root.at = Math.max(0, root.at - 1); list.positionViewAtIndex(root.at, ListView.Contain) }
        }
        Rectangle { y: 57; width: parent.width; height: 1; color: "#14ffffff" }
        ListView {
            id: list
            x: 8; y: 58; width: parent.width - 16; height: parent.height - 58 - foot.height
            clip: true; bottomMargin: 8
            boundsBehavior: Flickable.StopAtBounds
            model: root.hits
            delegate: Item {
                id: hit
                required property var modelData
                required property int index
                readonly property string text: modelData.title
                signal clicked()
                onClicked: root.go(index)
                width: list.width; height: (modelData.head ? 32 : 0) + Theme.px(46)
                Accessible.role: Accessible.ListItem
                Accessible.name: modelData.title
                Accessible.selected: root.at === index
                Words { visible: !!hit.modelData.head; x: 14; y: 12; text: hit.modelData.head || ""; size: 12; color: Theme.dim }
                Item {
                    width: parent.width; height: Theme.px(46); anchors.bottom: parent.bottom
                    Rectangle { anchors.fill: parent; radius: 9; color: root.at === hit.index ? "#2a2b30" : "transparent" }
                    Icon { x: 14; anchors.verticalCenter: parent.verticalCenter; name: hit.modelData.icon; size: 17; color: Theme.dim }
                    Column {
                        x: 44; anchors.verticalCenter: parent.verticalCenter; width: parent.width - x - side.width - 24
                        Words { width: parent.width; elide: Text.ElideRight; text: hit.modelData.title }
                        Words { visible: !!hit.modelData.sub; width: parent.width; elide: Text.ElideRight; text: hit.modelData.sub || ""; size: 12; color: Theme.dim }
                    }
                    Row {
                        id: side
                        anchors.right: parent.right; anchors.rightMargin: 14; anchors.verticalCenter: parent.verticalCenter; spacing: 4
                        Repeater { model: hit.modelData.keys || []; Key { required property string modelData; text: modelData } }
                        Words { visible: hit.modelData.state !== undefined && hit.modelData.state !== null; text: hit.modelData.state ? "On" : "Off"; color: hit.modelData.state ? Theme.text : Theme.dim }
                    }
                    MouseArea { anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onPositionChanged: root.at = hit.index; onClicked: hit.clicked() }
                }
            }
            Words { visible: list.count === 0; x: 14; y: 22; text: "Nothing called that. Try another word."; color: Theme.dim }
        }
        Item {
            id: foot
            anchors.bottom: parent.bottom; width: parent.width; height: root.height < 420 ? 0 : 44; visible: height > 0
            Rectangle { width: parent.width; height: 1; color: "#14ffffff" }
            Row {
                anchors.right: parent.right; anchors.rightMargin: 18; anchors.verticalCenter: parent.verticalCenter; spacing: 9
                Words { anchors.verticalCenter: parent.verticalCenter; text: root.hits[root.at] && root.hits[root.at].kind !== "do" && !root.hits[root.at].stays ? "Go to it" : "Do it"; color: Theme.dim }
                Key { text: "Enter" }
                Item { width: 4; height: 1 }
                Words { anchors.verticalCenter: parent.verticalCenter; text: "Close"; color: Theme.dim }
                Key { text: "Esc" }
            }
        }
    }
}
