// SPDX-License-Identifier: GPL-3.0-or-later
// What's new in this version, once after an update (whatsnew in the Python window), from the changelog Sluice carries:
// a text to read (TextDialog.qml) that remembers it was seen when it closes.
import QtQuick
import Sluice

TextDialog {
    property var mixer: null
    title: "What's new"
    widest: 640
    onClosed: if (mixer) mixer.edit("set_notified_version", JSON.stringify([mixer.version]))
}
