"""V R7 (BACKLOG_ECHO.md:1621): the VPN watchdog — the owner's question «разрешить один раз подтвердить UAC для сторожа VPN?»; the 13.11 ruling lets the system turn the VPN off and on only without the Happ-settings (yes/no). The network (K9) is external: the watchdog warns, the VPN without UAC is not cured.

Acceptance: «смена сервера в журнале» — a server change (the network the call routes through, the VPN guard toggles the server) must land in the call journal, not only in the volatile ``instant.call_trace``. When the Happ-settings forbid the change (E19.1 not green), the refusal must also be journaled.

Drives the REAL ControlledMedia through the ``call`` rig of test_h3_tempo (the real ear, the real chain, the real wire on the world's clock). The test asserts the journal records the change (or the refusal).

Red now: ``switch_network``/``switch_route`` write to ``instant.call_trace`` only (and only when E19.1 is green); the call journal (the world's log, which records every call event) never sees the change nor the refusal. The assertions fail on AssertionError.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from echo_sync import instant                                                              # noqa: E402
from test_h3_tempo import TICK, call                                                       # noqa: E402


def _green(monkeypatch, tmp_path):
    """Make E19.1 green so the switch is allowed (the row's «без Happ-настроек»: the flag off blocks the switch entirely)."""
    import echo_sync
    store = tmp_path / 'waves_state.json'
    store.write_text('{"e19_1": {"green": true}}', encoding='utf-8')
    monkeypatch.setattr(echo_sync, 'feature_store_path', str(store), raising=False)


def test_a_network_server_change_mid_call_is_recorded_in_the_call_journal(call, monkeypatch, tmp_path):
    """Acceptance: «смена сервера в журнале» — when the network server changes mid-call (the VPN guard toggles the server),
    the change is written to the call journal (the world's log, which records every call event), not only to the volatile ``instant.call_trace``."""
    _green(monkeypatch, tmp_path)
    rig = call(tempo=None)
    before_log = len(rig.w.log)
    rig.c.switch_network('wifi', 'cellular')
    rig.pump(TICK)
    journal_entries = [line for line in rig.w.log[before_log:] if 'network' in line.lower() or 'cellular' in line.lower() or 'server' in line.lower()]
    assert journal_entries, (
        f'the network server change "wifi -> cellular" was not recorded in the call journal; '
        f'log lines: {rig.w.log[before_log:]!r}; instant.call_trace: {list(instant.call_trace)!r}'
    )
    rig.close()


def test_a_route_server_change_mid_call_is_recorded_in_the_call_journal(call, monkeypatch, tmp_path):
    """Acceptance: «смена сервера в журнале» — a route change (the server the call routes through) mid-call must also land in the journal."""
    _green(monkeypatch, tmp_path)
    rig = call(tempo=None)
    before_log = len(rig.w.log)
    rig.c.switch_route('AirPods', 'speaker')
    rig.pump(TICK)
    journal_entries = [line for line in rig.w.log[before_log:] if 'route' in line.lower() or 'speaker' in line.lower() or 'server' in line.lower()]
    assert journal_entries, (
        f'the route server change "AirPods -> speaker" was not recorded in the call journal; log lines: {rig.w.log[before_log:]!r}'
    )
    rig.close()


def test_when_happ_settings_forbid_the_change_the_refusal_is_journaled(call, monkeypatch, tmp_path):
    """The row's «только без Happ-настроек»: when E19.1 is NOT green (Happ-settings present), the switch must be REFUSED and the refusal must be journaled — not silently dropped."""
    rig = call(tempo=None)
    before_log = len(rig.w.log)
    rig.c.switch_network('wifi', 'cellular')
    rig.pump(TICK)
    journal_entries = [line for line in rig.w.log[before_log:] if 'refus' in line.lower() or 'network' in line.lower() or 'cellular' in line.lower() or 'happ' in line.lower()]
    assert journal_entries, (
        f'the refusal of the server change (Happ-settings present) was not recorded in the call journal; log lines: {rig.w.log[before_log:]!r}'
    )
    rig.close()
