// SPDX-License-Identifier: GPL-3.0-or-later
// How a meter follows a sound (0.16.0-beta.1; its own part since 0.16.0-beta.10): `live` is the sound now, 0 to 1 of the meter;
// `shown` is what to draw: quick up (about 60 ms), slow down (about 600 ms), so it glides and never jitters.
import QtQuick
import Sluice

Item {
    id: root
    property real live: 0
    property bool muted: false
    property real shown: 0
    readonly property real aim: muted ? 0 : Math.max(0, Math.min(1, live))
    onAimChanged: step()
    Component.onCompleted: step()   // (0.16.0-beta.3: a sound that is there from the start, and never changes)
    // (0.16.0-beta.2) a meter that cannot be seen (the other tab, a window in the tray) neither counts nor draws; it
    // starts again from the sound as it is when it shows
    function step() {
        if (!visible) { fall.stop(); return }
        if (aim > shown) shown += (aim - shown) * 0.85
        else shown += (aim - shown) * Math.min(1, Theme.frameMs / 600)
        if (Math.abs(shown - aim) < 0.002) shown = aim
        fall.running = shown !== aim
    }
    // (0.16.0-beta.3) the fall goes on by itself: a channel gone silent sends 0 again and again, which is no change, so
    // the meter stayed lit where the sound stopped. This runs only while the meter is not yet at the sound.
    Timer { id: fall; interval: Theme.frameMs; repeat: true; onTriggered: root.step() }
    onVisibleChanged: { if (visible) shown = aim; step() }
}
