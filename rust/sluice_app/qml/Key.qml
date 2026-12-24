// SPDX-License-Identifier: GPL-3.0-or-later
// A key of the keyboard, drawn (0.16.0-beta.10).
import QtQuick
import Sluice

Rectangle {
    property string text: ""
    implicitWidth: Math.max(Theme.px(21), label.implicitWidth + 12); implicitHeight: Theme.px(21)
    radius: 5
    border.color: "#0a0b0c"
    gradient: Gradient { GradientStop { position: 0; color: "#2f3034" } GradientStop { position: 1; color: "#1c1d20" } }
    Words { id: label; anchors.centerIn: parent; text: parent.text; size: 11.5; weight: 1; color: Theme.text2 }
}
