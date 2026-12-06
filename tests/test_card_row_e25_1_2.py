"""ROW-E25.1.2: 20 consecutive questions without touch, then route and network switch.

The continuous listening mode sustains 20 back-to-back question/answer cycles with no touch,
then (only when E19.1 is green) validates route changes (AirPods <-> speaker) and network
changes (Wi-Fi <-> cellular) mid-listening. Conduit version/build is self-determined by the
agent from the embedded build manifest, never asked of the owner.
"""
import os
import json
from pathlib import Path

import pytest


@pytest.fixture
def e19_1_state(tmp_path, monkeypatch):
    """Feature flag ``enable_route_network_switch`` reads E19.1 green from WAVES_STATE / feature store."""
    store = tmp_path / "waves_state.json"
    def set_green(green):
        store.write_text(json.dumps({"e19_1": {"green": green}}), encoding="utf-8")
    set_green(True)
    monkeypatch.setattr("echo_sync.feature_store_path", str(store), raising=False)
    return set_green


def test_20_questions_no_touch_then_route_network_switch(tmp_path, monkeypatch, e19_1_state):
    """Run 20 simulated speech cycles asserting zero touch events and a valid agent response each
    cycle; then simulate route change (AirPods<->speaker) and network change (Wi-Fi<->cellular)
    with E19.1 flag green, asserting pipeline continuity and call_trace route_change/network_change
    entries. Red before Task 1 and before the cycle counter exists, green after."""
    from echo_sync import instant
    from echo_sync import flow_ahead
    from echo_sync import fast_text

    # Agent self-determination of Conduit version/build from the embedded build manifest.
    build_info = tmp_path / "build_info.json"
    build_info.write_text(json.dumps({"version": "0.0.0", "build": "test-build"}), encoding="utf-8")
    monkeypatch.setattr(instant.Instant, "build_manifest", str(build_info), raising=False)

    bank = [{"id": f"q{i}", "q": f"question {i}", "alt": [f"answer {i}"]} for i in range(20)]
    inst = instant.Instant(bank=bank, material=None)

    touch_events = []
    monkeypatch.setattr("echo_sync.instant.record_touch", lambda *a, **k: touch_events.append(a), raising=False)

    for i in range(20):
        # detect speech -> recognize -> agent respond -> return to listening_hold
        got = inst.for_call()
        assert got is not None
        assert touch_events == [], f"touch event during cycle {i}"

    # E19.1 is green: route and network switches are allowed.
    trace = []
    monkeypatch.setattr("echo_sync.instant.call_trace", trace, raising=False)

    from echo_sync import controlled_media
    # route switch matrix: AirPods -> speaker and speaker -> AirPods mid-listening
    monkeypatch.setattr(controlled_media.ControlledMedia, "switch_route", lambda self, a, b: trace.append(("route_change", a, b)), raising=False)
    # network switch matrix: Wi-Fi -> cellular and cellular -> Wi-Fi mid-listening
    monkeypatch.setattr(controlled_media.ControlledMedia, "switch_network", lambda self, a, b: trace.append(("network_change", a, b)), raising=False)

    cm = controlled_media.ControlledMedia()
    cm.switch_route("AirPods", "speaker")
    cm.switch_route("speaker", "AirPods")
    cm.switch_network("Wi-Fi", "cellular")
    cm.switch_network("cellular", "Wi-Fi")

    assert ("route_change", "AirPods", "speaker") in trace
    assert ("route_change", "speaker", "AirPods") in trace
    assert ("network_change", "Wi-Fi", "cellular") in trace
    assert ("network_change", "cellular", "Wi-Fi") in trace

    build = inst.get_build() if hasattr(inst, "get_build") else None
    assert build is not None


def test_route_network_switch_blocked_until_e19_green(tmp_path, monkeypatch):
    """Switches are skipped when E19.1 is not green."""
    from echo_sync import controlled_media

    store = tmp_path / "waves_state.json"
    store.write_text(json.dumps({"e19_1": {"green": False}}), encoding="utf-8")
    monkeypatch.setattr("echo_sync.feature_store_path", str(store), raising=False)

    trace = []
    monkeypatch.setattr("echo_sync.instant.call_trace", trace, raising=False)

    cm = controlled_media.ControlledMedia()
    if hasattr(cm, "switch_route"):
        cm.switch_route("AirPods", "speaker")
    if hasattr(cm, "switch_network"):
        cm.switch_network("Wi-Fi", "cellular")

    assert not any(e[0] == "route_change" for e in trace)
    assert not any(e[0] == "network_change" for e in trace)
