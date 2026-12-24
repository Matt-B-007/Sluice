// SPDX-License-Identifier: GPL-3.0-or-later
// An icon (0.16.0-beta.10), by its name: a letter of Sluice's own icon font (tools/make-fonts.py makes the font and the list
// below), so it is sharp at any size, in any colour, and nothing has to be installed for it.
import QtQuick
import Sluice

Text {
    property string name: ""
    property real size: 16
    readonly property var letters: ({
        // [icons
        "mic": "\ue100", "mic-off": "\ue101", "monitor": "\ue102", "globe": "\ue103", "gamepad-2": "\ue104", "message-circle": "\ue105",
        "music": "\ue106", "bell": "\ue107", "video": "\ue108", "audio-lines": "\ue109", "headphones": "\ue10a", "headphone-off": "\ue10b",
        "radio": "\ue10c", "radio-off": "\ue10d", "link": "\ue10e", "unlink": "\ue10f", "plus": "\ue110", "search": "\ue111",
        "ellipsis": "\ue112", "chevron-down": "\ue113", "chevron-right": "\ue114", "chevron-up": "\ue115", "chevrons-up-down": "\ue116", "volume-2": "\ue117",
        "volume-x": "\ue118", "volume-1": "\ue119", "circle-check": "\ue11a", "triangle-alert": "\ue11b", "circle-x": "\ue11c", "circle-alert": "\ue11d",
        "circle": "\ue11e", "x": "\ue11f", "check": "\ue120", "settings": "\ue121", "app-window": "\ue122", "download": "\ue123",
        "archive": "\ue124", "circle-question-mark": "\ue125", "arrow-left": "\ue126", "ear": "\ue127", "play": "\ue128", "circle-play": "\ue129",
        "sliders-horizontal": "\ue12a", "pencil": "\ue12b", "trash-2": "\ue12c", "power": "\ue12d", "sparkles": "\ue12e", "wand-sparkles": "\ue12f",
        "rotate-ccw": "\ue130", "keyboard": "\ue131", "refresh-cw": "\ue132", "activity": "\ue133", "menu": "\ue134", "layers": "\ue135"
        // icons]
    })
    text: letters[name] || ""
    color: Theme.text
    font.family: Theme.iconFamily
    font.pixelSize: Theme.px(size)
    width: Theme.px(size); height: Theme.px(size)
    lineHeightMode: Text.FixedHeight; lineHeight: Theme.px(size)
    horizontalAlignment: Text.AlignHCenter
    Accessible.ignored: true
}
