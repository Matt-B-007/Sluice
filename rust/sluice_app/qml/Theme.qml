// SPDX-License-Identifier: GPL-3.0-or-later
// Sluice's colours and fonts in both looks (looks.PALETTES and ui_hud in the Python window). Main sets `look`.
pragma Singleton
import QtQuick

QtObject {
    property string look: "console"
    property real glass: 0
    // Settings › Accessibility: Text size (normal, large, larger) and Reduce effects (no glows or moving rings)
    property string textSize: "normal"
    property bool reduce: false
    readonly property real textScale: textSize === "larger" ? 1.3 : textSize === "large" ? 1.15 : 1.0
    function px(n) { return Math.round(n * textScale) }
    property string dataDir: ""
    // Settings › Appearance (the Console look): the accent colour, on hovered and focused edges, dialogs and the tour.
    // Clean keeps Listen blue. None of the six is near Listen blue, Broadcast orange, muted red or live green.
    property string accentKey: "plasma"
    readonly property var accents: ({ plasma: "#9d7bff", arc: "#1ee3ff", nebula: "#ff4fa3", toxic: "#b6f22e", solar: "#ffe14a", chrome: "#e6eaf0" })
    readonly property var accentNames: [["plasma", "Plasma (violet)"], ["arc", "Arc (cyan)"], ["nebula", "Nebula (pink)"], ["toxic", "Toxic (lime)"], ["solar", "Solar (yellow)"], ["chrome", "Chrome (silver)"]]
    readonly property color accent: clean ? listen : (accents[accentKey] || accents.plasma)
    // Settings › Appearance: Smoothness, how often the moving parts redraw (Reduce effects: always Light). Max follows the
    // audio: at the usual buffer a new level comes about 47 times a second, so drawing faster would show nothing new.
    property string smoothness: "smooth"
    // Settings › Appearance › Dial readout (the Console look): the small live display under each dial's number, in one of
    // sixteen styles: the same on every dial ("all"), each channel its own ("each"), or chosen by the channel's kind ("auto")
    property string readoutMode: "auto"
    property string readoutAll: "A"
    property var readoutEach: ({})
    readonly property var readoutStyles: [
        ["A", "Pulse bars", "Mirrored bars scroll across like a voice print. Each word is a burst; pauses go flat."],
        ["B", "Phosphor scope", "An oscilloscope trace that swells with the sound and leaves a fading afterglow."],
        ["C", "Spectrum", "Sixteen bars that leap with the sound, with white caps that fall slowly. They follow loudness, not pitch."],
        ["D", "Dot matrix", "A scrolling LED grid: each column is a moment, lit from the bottom up."],
        ["E", "Vectorscope", "A cloud of points that blooms with loudness and swirls as the sound changes."],
        ["F", "Waterfall", "Rows of light rain downward: new sound appears at the top and fades as it falls."],
        ["G", "Atom", "Three electrons orbit a glowing nucleus. They spin faster and the core flares as it gets louder."],
        ["H", "Radar", "A sweep circles the scope and leaves a blip wherever there was sound; louder blips sit further out."],
        ["I", "DNA helix", "A double helix twists past. Its strands pull apart on loud moments and close in silence."],
        ["J", "Heartbeat", "A monitor trace: every burst of sound is a beat, and silence is a flatline."],
        ["K", "Warp rings", "Rings launch from the centre on each beat and race outward like a jump to lightspeed."],
        ["L", "Code rain", "Glyphs stream down the centre of the dial, behind the number: faster and denser when it is louder."],
        ["M", "Holo cube", "A wireframe cube turns like a hologram. It grows with the sound and shrinks back in silence."],
        ["N", "Ion thruster", "Particles burst out of a glowing core: more of them, faster and further, the louder it is."],
        ["O", "Pulsar", "A star whose outline pulses with the sound, with a fading echo of the moment before."],
        ["P", "Neural net", "A web of nodes; every sound fires synapses that flash and fade. Loud moments light up chains."]]
    function validStyle(l) { return typeof l === "string" && l.length === 1 && "ABCDEFGHIJKLMNOP".indexOf(l) >= 0 }
    // Auto by kind: a heartbeat for voices, warp rings for games, a spectrum for music, pulse bars for everything else
    function autoStyle(channel) {
        if (!channel) return "A"
        var name = (channel.label || "").toLowerCase(), apps = (channel.apps || []).join(" ").toLowerCase()
        if ((channel.devices || []).length > 0 || ["chat", "voice", "discord", "call", "team"].some(function(w) { return name.indexOf(w) >= 0 })) return "J"
        if (name.indexOf("game") >= 0 || apps.indexOf("steam") >= 0) return "K"
        if (["music", "spotify", "song", "radio"].some(function(w) { return (name + " " + apps).indexOf(w) >= 0 })) return "C"
        return "A"
    }
    function styleFor(channel) {
        if (readoutMode === "all") return validStyle(readoutAll) ? readoutAll : "A"
        if (readoutMode === "each" && channel && validStyle(readoutEach[channel.id])) return readoutEach[channel.id]
        return autoStyle(channel)
    }
    // Settings › Appearance › Show levels as: "both" (percent and dB), "percent" or "db"
    property string levelUnits: "both"
    readonly property int frameMs: reduce || smoothness === "light" ? 66 : smoothness === "max" ? 22 : 33
    readonly property bool clean: look === "clean"
    readonly property bool frosted: clean && glass > 0

    readonly property color bg: clean ? "#16181d" : "#07090c"
    readonly property color panel: clean ? (frosted ? "#1affffff" : "#22252c") : "#0b0e13"
    readonly property color cleanPanel: "#22252c"
    readonly property color deep: clean ? "#2e000000" : "#080a0e"
    readonly property color edge: clean ? "#2effffff" : "#26303d"
    readonly property color edgeHi: clean ? "#47ffffff" : "#3a4a5e"
    readonly property color text: clean ? "#ffffff" : "#eef2f7"
    readonly property color text2: clean ? "#e2e2ea" : "#c7d0db"
    readonly property color dim: clean ? "#ababb6" : "#8b97a6"
    readonly property color faint: clean ? "#82828e" : "#5d6878"
    readonly property color segOff: clean ? "#24ffffff" : "#1a2029"
    readonly property color listen: clean ? "#0a84ff" : "#5aa2f5"
    readonly property color listenText: clean ? "#6cb4ff" : "#8cbcf7"
    readonly property color cast: clean ? "#ff9f0a" : "#ff9f43"
    readonly property color castText: clean ? "#ffc46b" : "#ffb877"
    readonly property color mute: clean ? "#ff453a" : "#ff5d5d"
    readonly property color muteText: clean ? "#ff8f87" : "#ff8a8a"
    readonly property color live: clean ? "#30d158" : "#3ddc84"
    readonly property color warn: clean ? "#ffd60a" : "#f2b84b"
    readonly property color record: clean ? "#64d2ff" : "#5eead4"

    // the fonts Sluice ships (sluice/data/fonts)
    property FontLoader inter: FontLoader { source: dataDir ? dataDir + "fonts/Inter-SemiBold.ttf" : "" }
    property FontLoader interRegular: FontLoader { source: dataDir ? dataDir + "fonts/Inter-Regular.ttf" : "" }
    property FontLoader chakra: FontLoader { source: dataDir ? dataDir + "fonts/ChakraPetch-SemiBold.ttf" : "" }
    property FontLoader mono: FontLoader { source: dataDir ? dataDir + "fonts/JetBrainsMono-Medium.ttf" : "" }
    readonly property string textFamily: inter.name || "Inter"
    readonly property string hudFamily: chakra.name || "Chakra Petch"
    readonly property string monoFamily: mono.name || "JetBrains Mono"

    function mixColor(id) { return id === "monitor" ? listen : id === "stream" ? cast : record }
    function mixTextColor(id) { return id === "monitor" ? listenText : id === "stream" ? castText : record }
    function mixName(id) { return id === "monitor" ? "Listen" : id === "stream" ? "Broadcast" : "Recording" }
    // words as each look writes them: Console in capitals, Clean as written
    function cased(s) { return clean ? s : s.toUpperCase() }
    function look_(name) { return dataDir + "look/" + name + ".png" }

    // the dial's scale (ui_hud.db_to_pos): 0-100% fills up to the 100% mark at 80% of the travel, the boost to +12 dB the rest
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
    function posToDb(pos) {
        pos = Math.max(0, Math.min(1, pos))
        if (pos <= normalAt) return pctToDb(100 * pos / normalAt)
        return pctToDb(100 + (pos - normalAt) / (1 - normalAt) * (topPct - 100))
    }
    function levelText(db) { return db <= minDb ? "0%" : Math.round(dbToPct(db)) + "%" }
    function dbText(db) {
        if (db <= minDb) return "−∞ dB"
        return (db > 0 ? "+" : "") + db.toFixed(1).replace("-", "−") + " dB"
    }
}
