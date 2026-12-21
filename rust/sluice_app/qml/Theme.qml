// SPDX-License-Identifier: GPL-3.0-or-later
// Sluice's one look (0.16.0-beta.1): dark, calm surfaces, and colour only where it means something.
//   cyan-white  You (what you hear) and the text
//   orange      Stream (what OBS gets)
//   red         muted, and nothing else
//   green       the microphone is live (the tray), all good (health)
//   yellow      something you have on for a moment (Solo), a warning
// The three looks (Console, Clean and Glass) went in 0.16.0-beta.1. The old names (listen, cast, clean…) are kept so the
// dialogs that use them read the new colours without each being rewritten.
pragma Singleton
import QtQuick

QtObject {
    // Settings › App: Text size (normal, large, larger) and Reduce motion (no shine, the lightest redrawing)
    property string textSize: "normal"
    property bool reduce: false
    readonly property real textScale: textSize === "larger" ? 1.3 : textSize === "large" ? 1.15 : 1.0
    function px(n) { return Math.round(n * textScale) }
    property string dataDir: ""
    // how often the moving parts redraw: 30 times a second, 15 with Reduce motion
    readonly property int frameMs: reduce ? 66 : 33

    // ------------------------------------------------------------------------------------------------ the colours
    readonly property color bg: "#070b0e"
    readonly property color surface: "#0b1216"
    readonly property color surfaceHi: "#0f181d"
    readonly property color sheet: "#0d151a"
    readonly property color you: "#d4eef6"
    readonly property color stream: "#ff8a2a"
    readonly property color streamText: "#ffb27a"
    readonly property color red: "#ff4d3d"
    readonly property color green: "#3ddc84"
    readonly property color yellow: "#ffc21a"
    readonly property color line: "#14d4eef6"       // dividers
    readonly property color tick: "#40d4eef6"       // the cards' corner marks
    readonly property color fill: "#0fd4eef6"       // a button at rest
    readonly property color fillHi: "#1fd4eef6"     // a button pointed at

    // the old names, for the dialogs (one look: "clean" so they write words as written, not in capitals)
    readonly property bool clean: true
    readonly property bool frosted: false
    readonly property color panel: surface
    readonly property color edge: "#26d4eef6"
    readonly property color edgeHi: "#40d4eef6"
    readonly property color text: you
    readonly property color text2: "#b8ccd3"
    readonly property color dim: "#6f8c97"
    readonly property color faint: "#3f5560"
    readonly property color segOff: "#24d4eef6"
    readonly property color listen: you
    readonly property color listenText: you
    readonly property color cast: stream
    readonly property color castText: streamText
    readonly property color mute: red
    readonly property color muteText: "#ff8f86"
    readonly property color live: green
    readonly property color warn: yellow
    readonly property color record: "#64d2ff"
    readonly property color accent: you

    // ------------------------------------------------------------------------------------------------- the fonts
    // Space Grotesk for words, IBM Plex Mono for numbers (both under the SIL Open Font License: sluice/data/fonts),
    // renamed "Sluice Grotesk" and "Sluice Mono" so an installed copy is never mixed in (tools/rename-fonts.py)
    property FontLoader grotesk: FontLoader { source: dataDir ? dataDir + "fonts/SpaceGrotesk-Regular.woff" : "" }
    property FontLoader groteskLight: FontLoader { source: dataDir ? dataDir + "fonts/SpaceGrotesk-Light.woff" : "" }
    property FontLoader groteskMedium: FontLoader { source: dataDir ? dataDir + "fonts/SpaceGrotesk-Medium.woff" : "" }
    property FontLoader plex: FontLoader { source: dataDir ? dataDir + "fonts/IBMPlexMono-Regular.woff" : "" }
    property FontLoader plexMedium: FontLoader { source: dataDir ? dataDir + "fonts/IBMPlexMono-Medium.woff" : "" }
    readonly property string textFamily: grotesk.name || "Space Grotesk"
    readonly property string lightFamily: groteskLight.name || textFamily
    readonly property string mediumFamily: groteskMedium.name || textFamily
    readonly property string hudFamily: textFamily
    readonly property string monoFamily: plex.name || "IBM Plex Mono"
    readonly property string monoMediumFamily: plexMedium.name || monoFamily

    function mixColor(id) { return id === "monitor" ? you : id === "stream" ? stream : record }
    function mixTextColor(id) { return id === "monitor" ? you : id === "stream" ? streamText : record }
    function mixName(id) { return id === "monitor" ? "You" : id === "stream" ? "Stream" : "Recording" }
    function cased(s) { return s }

    // the level's scale: 0-100% fills up to the 100% mark at 80% of the ring, the boost to +12 dB the rest
    readonly property real normalAt: 0.8
    readonly property real minDb: -60
    readonly property real maxDb: 12
    function dbToPct(db) { return db <= minDb ? 0 : 100 * Math.pow(10, Math.min(db, maxDb) / 60) }
    function pctToDb(pct) { return pct <= 0 ? minDb : Math.max(minDb, Math.min(maxDb, 60 * Math.log10(pct / 100))) }
    readonly property real topPct: 100 * Math.pow(10, maxDb / 60)
    function dbToPos(db) {
        var pct = dbToPct(db)
        if (pct <= 100) return normalAt * pct / 100
        return Math.min(1, normalAt + (1 - normalAt) * (pct - 100) / (topPct - 100))
    }
    // (0.16.0-beta.6) how far a ring lights for a sound: as the dial's own scale above -40 dB, nothing under -50 dB, and
    // fading in between. The dial's scale lit a tenth of the ring at -59 dB, so a microphone's hiss or a hum kept a sliver
    // lit and a ring never went clear.
    readonly property real meterFloorDb: -50
    function meterPos(db) {
        if (db <= meterFloorDb) return 0
        var p = dbToPos(db)
        return db >= meterFloorDb + 10 ? p : p * (db - meterFloorDb) / 10
    }
    function posToDb(pos) {
        pos = Math.max(0, Math.min(1, pos))
        if (pos <= normalAt) return pctToDb(100 * pos / normalAt)
        return pctToDb(100 + (pos - normalAt) / (1 - normalAt) * (topPct - 100))
    }
    function levelText(db) { return db <= minDb ? "0%" : Math.round(dbToPct(db)) + "%" }
    function pctNumber(db) { return db <= minDb ? "0" : String(Math.round(dbToPct(db))) }
    function dbText(db) {
        if (db <= minDb) return "−∞ dB"
        return (db > 0 ? "+" : "") + db.toFixed(1).replace("-", "−") + " dB"
    }
}
