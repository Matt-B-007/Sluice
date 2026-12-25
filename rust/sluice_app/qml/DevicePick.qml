// SPDX-License-Identifier: GPL-3.0-or-later
// Choosing your microphone or your headphones (0.16.0-beta.10: one list, for Settings, Output's panel and first run).
import QtQuick
import Sluice

SluiceCombo {
    property var win: null
    property string kind: "input"           // "input" or "output"
    readonly property bool isInput: kind === "input"
    readonly property string now: { win.settings; return isInput ? (win.micChannel ? (win.micChannel.devices || [])[0] || "" : "") : (win.mixById("monitor").device || "") }
    height: Theme.px(32)
    model: isInput ? [["", "Your default microphone"]].concat(win.sourceList.filter(function(s) { return s[0].indexOf(".monitor") < 0 }))
                   : [["", "Your default output"]].concat(win.sinkList)
    textRole: "1"
    // (one that is unplugged: its own name. 0.16.0-beta.12: by `selected`; the list's own place in it goes to the first line
    // when the list changes, so it said "Your default output" while nothing was heard)
    displayText: selected >= 0 && model[selected] ? model[selected][1] : now + " (not connected)"
    selected: { for (var i = 0; i < model.length; i++) if (model[i][0] === now) return i; return -1 }
    enabled: !isInput || !!win.micChannel
    onActivated: function(i) {
        // (0.16.0-beta.12: the first input is the one shown, and the one changed; a second one on the channel stays)
        if (isInput) win.edit("set_devices", [win.micChannel.id, [model[i][0]].concat((win.micChannel.devices || []).slice(1))])
        else win.edit("set_mix_device", ["monitor", model[i][0]])
    }
    Accessible.name: isInput ? "Microphone" : "Headphones"
}
