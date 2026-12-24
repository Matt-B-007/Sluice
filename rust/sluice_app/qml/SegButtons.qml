// SPDX-License-Identifier: GPL-3.0-or-later
// A short choice side by side, the chosen one raised (0.16.0-beta.10). With `maxWidth` it uses the short words (a third entry in an
// option) when the long ones do not fit.
import QtQuick
import Sluice

Rectangle {
    id: root
    property var options: []     // [[value, words, short words], …]
    property var current
    property bool tight: false
    property real maxWidth: 10000
    readonly property bool brief: full.implicitWidth + 4 > maxWidth
    signal picked(var value)
    implicitWidth: row.implicitWidth + 4; implicitHeight: Theme.px(tight ? 27 : 31)
    width: implicitWidth; height: implicitHeight
    radius: 9; color: Theme.well; border.color: "#26272b"
    Row { id: full; visible: false; Repeater { model: root.options; Words { required property var modelData; text: modelData[1]; rightPadding: root.tight ? 20 : 26 } } }
    Row {
        id: row
        x: 2; y: 2
        Repeater {
            model: root.options
            Item {
                id: option
                required property var modelData
                readonly property string text: root.brief && modelData[2] !== undefined ? modelData[2] : modelData[1]
                readonly property bool chosen: root.current === modelData[0]
                signal clicked()
                onClicked: root.picked(modelData[0])
                width: optionWords.implicitWidth + (root.tight ? 20 : root.brief ? 16 : 26); height: root.height - 4
                activeFocusOnTab: true
                Accessible.role: Accessible.RadioButton
                Accessible.name: modelData[1]
                Accessible.checked: chosen
                Keys.onSpacePressed: clicked()
                Keys.onReturnPressed: clicked()
                Rectangle { anchors.fill: parent; radius: 7; color: option.chosen ? "#303136" : area.containsMouse ? Theme.hover : "transparent"; border.color: option.activeFocus && option.byKeys ? Theme.dim : "transparent" }
                Words { id: optionWords; anchors.centerIn: parent; text: option.text; size: root.tight ? 12.5 : 13; weight: option.chosen ? 1 : 0; color: option.chosen ? "#ffffff" : "#b4b5b9" }
                property bool byKeys: false
                property bool byMouse: false
                onActiveFocusChanged: { byKeys = activeFocus && !byMouse; byMouse = false }
                MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onPressed: option.byMouse = !option.activeFocus; onClicked: { option.forceActiveFocus(); option.clicked() } }
            }
        }
    }
}
