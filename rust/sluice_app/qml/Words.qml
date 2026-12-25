// SPDX-License-Identifier: GPL-3.0-or-later
// Words in Sluice's lettering (0.16.0-beta.10): `size` follows Text size, `weight` is 0 (plain), 1 (medium) or 2 (semi-bold).
import QtQuick
import Sluice

Text {
    id: root
    property real size: 13
    property int weight: 0
    color: Theme.text
    font.family: weight === 2 ? Theme.boldFamily : weight === 1 ? Theme.mediumFamily : Theme.textFamily
    font.pixelSize: Theme.px(size)
    textFormat: Text.PlainText
    // (0.16.0-beta.13) a name cut short is shown whole while the mouse rests on it (Main draws it)
    HoverHandler { enabled: root.truncated; onHoveredChanged: { if (hovered) Theme.askTip(root, root.text); else Theme.dropTip(root) } }
}
