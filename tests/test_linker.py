# SPDX-License-Identifier: GPL-3.0-or-later
from sluice.linker import NullLinker, PortSnapshot, stereo_pair


def test_stereo_pair_orders_left_then_right_and_ignores_extras():
    ports = ["dev:playback_FR", "dev:playback_RL", "dev:playback_FL", "dev:playback_LFE"]
    assert stereo_pair(ports) == ["dev:playback_FL", "dev:playback_FR"]
    assert stereo_pair(["x:out_R", "x:out_L"]) == ["x:out_L", "x:out_R"]
    assert stereo_pair(["mic:capture_MONO"]) == ["mic:capture_MONO"]
    assert stereo_pair([]) == []


def test_snapshot_filters_by_node_even_when_names_share_a_prefix():
    snap = PortSnapshot(
        outputs=["sluice_ch_game:monitor_FL", "sluice_ch_game:monitor_FR", "sluice_ch_game_2:monitor_FL"],
        inputs=["dev:playback_FL", "dev:playback_FR", "other:playback_FL"],
    )
    assert snap.outputs("sluice_ch_game") == ["sluice_ch_game:monitor_FL", "sluice_ch_game:monitor_FR"]
    assert snap.inputs("dev") == ["dev:playback_FL", "dev:playback_FR"]
    assert snap.outputs("unknown") == []


def test_node_names_containing_colons_still_work():
    snap = PortSnapshot(outputs=["alsa_input.usb-Foo:0:capture_FL"])
    assert snap.outputs("alsa_input.usb-Foo:0") == ["alsa_input.usb-Foo:0:capture_FL"]


class FakePipewire:
    """Pretends to be pw-link, remembering links and everything it was asked to do."""

    def __init__(self, links=(), refuse=()):
        self.links = set(links)
        self.refuse = set(refuse)
        self.calls = []

    def __call__(self, args):
        self.calls.append(list(args))
        if args == ["-l"]:
            text = "".join(f"{o}\n  |-> {i}\n{i}\n  |<- {o}\n" for o, i in sorted(self.links))
            return 0, text
        if args in (["-o"], ["-i"]):
            return 0, ""
        if args[0] == "-d":
            self.links.discard((args[1], args[2]))
            return 0, ""
        pair = (args[0], args[1])
        if pair in self.refuse:
            return 1, ""
        self.links.add(pair)
        return 0, ""


def test_null_linker_records_links_and_invents_ports():
    linker = NullLinker()
    assert linker.sync({("a", "b")}) == set()
    assert linker.links == {("a", "b")}
    assert linker.snapshot().outputs("node") == ["node:out_L", "node:out_R"]
    linker.shutdown()
    assert linker.links == set()


# ---------------------------------------------------------------- watching the graph instead of looking on a clock (0.11.5)
class _FakeProcess:
    def __init__(self, lines):
        import io

        self.stdout = io.StringIO("".join(line + "\n" for line in lines))
        self.alive = True

    def poll(self):
        return None if self.alive else 0

    def terminate(self):
        self.alive = False

    def wait(self, timeout=None):
        return 0

    def kill(self):
        self.alive = False
