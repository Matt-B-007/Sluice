// SPDX-License-Identifier: GPL-3.0-or-later
// Sluice's one look (0.16.0-beta.10): near-black, a faint warm light at the top, white and grey words, and colour only where
// it means something.
//   white   You (what you hear), and whatever is chosen
//   coral   Stream (what OBS gets); solid: your viewers don't hear you, or anything
//   green   all is well, you are heard
//   yellow  something needs a look
pragma Singleton
import QtQuick

QtObject {
    // Settings › App: Text size (normal, large, larger) and Reduce motion (no shine, the lightest redrawing)
    property string textSize: "normal"
    property bool reduce: false
    readonly property real textScale: textSize === "larger" ? 1.3 : textSize === "large" ? 1.15 : 1.0
    function px(n) { return Math.round(n * textScale) }
    property string dataDir: ""
    property int openDialogs: 0      // (0.16.0-beta.10: while one is open, the mixer's letter keys do nothing behind it)
    // (0.16.0-beta.12) what is open, the last one on top. When it closes, the one under it gets the keys again: they went to
    // nothing, so Escape no longer closed first run after Tune my mic, or a dialog the search had been opened over.
    property var openStack: []
    function opened(item) { openStack = openStack.filter(function(x) { return x !== item }).concat([item]); openDialogs = openStack.length }
    function closed(item) { openStack = openStack.filter(function(x) { return x !== item }); openDialogs = openStack.length }
    function focusBack(fallback) { if (openStack.length) openStack[openStack.length - 1].forceActiveFocus(); else if (fallback) fallback.forceActiveFocus() }
    // (0.16.0-beta.13) the whole of a name that is cut short, while the mouse rests on it
    property Item tipOver: null
    property string tip: ""
    function askTip(item, words) { tipOver = item; tip = words }
    function dropTip(item) { if (tipOver === item) { tipOver = null; tip = "" } }
    // how often the moving parts redraw: 30 times a second, 15 with Reduce motion
    readonly property int frameMs: reduce ? 66 : 33

    // ------------------------------------------------------------------------------------------------ the colours
    readonly property color bg: "#0d0e10"
    readonly property color glow: "#3a1719"         // the light at the top of the window
    readonly property color panel: "#121315"        // the side panel, the line at the bottom
    readonly property color sheet: "#17181b"        // dialogs and menus
    readonly property color well: "#08090a"         // what holds something: a slider's track, a choice, a text box
    readonly property color edge: "#1fffffff"
    readonly property color line: "#0fffffff"       // between rows
    readonly property color rule: "#1f2023"         // between the window's parts
    readonly property color group: "#08ffffff"      // a group of settings
    readonly property color chosen: "#2a2b2f"       // the chosen tab, section or line
    readonly property color text: "#f4f4f5"
    readonly property color text2: "#cecece"
    readonly property color dim: "#a0a1a6"
    readonly property color faint: "#7b7c80"
    readonly property color ink: "#131416"          // words on white or coral
    readonly property color you: text
    readonly property color stream: "#ff6b61"
    readonly property color streamText: "#ff8a80"
    readonly property color streamDark: "#301716"   // off your stream, and meant so (0.16.0-beta.17)
    readonly property color streamEdge: "#7a3a36"
    readonly property color red: stream             // muted, and what cannot be undone
    readonly property color green: "#59d499"
    readonly property color yellow: "#ffc94d"
    readonly property color hover: "#0dffffff"
    readonly property color hoverHi: "#1cffffff"
    readonly property color shade: "#b808090a"      // over the window while a dialog is open

    // ------------------------------------------------------------------------------------------------- the fonts
    // Inter for words and numbers, IBM Plex Mono for the bug report, and Sluice's icons (sluice/data/fonts), under names of
    // their own so an installed copy is never mixed in (tools/make-fonts.py)
    property FontLoader inter: FontLoader { source: dataDir ? dataDir + "fonts/Inter-Regular.woff" : "" }
    property FontLoader interMedium: FontLoader { source: dataDir ? dataDir + "fonts/Inter-Medium.woff" : "" }
    property FontLoader interBold: FontLoader { source: dataDir ? dataDir + "fonts/Inter-SemiBold.woff" : "" }
    property FontLoader plex: FontLoader { source: dataDir ? dataDir + "fonts/IBMPlexMono-Regular.woff" : "" }
    property FontLoader icons: FontLoader { source: dataDir ? dataDir + "fonts/SluiceIcons.woff" : "" }
    readonly property string textFamily: inter.name || "Inter"
    readonly property string mediumFamily: interMedium.name || textFamily
    readonly property string boldFamily: interBold.name || mediumFamily
    readonly property string monoFamily: plex.name || "IBM Plex Mono"
    readonly property string iconFamily: icons.name

    function mixName(id) { return id === "monitor" ? "You" : "Stream" }

    // the level's scale: 0-100% fills up to the 100% mark at 80% of the slider, the boost to +12 dB the rest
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
    // (0.16.0-beta.6) how far a meter lights for a sound: as the slider's own scale above -40 dB, nothing under -50 dB, and
    // fading in between. The slider's scale lit a tenth of the meter at -59 dB, so a microphone's hiss or a hum kept a
    // sliver lit and it never went clear.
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
