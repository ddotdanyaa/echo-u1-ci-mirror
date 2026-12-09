"""V U130 (backlog row 1787): the umbrella — the call path the umbrella relies on is alive (the last call 13.11).

Acceptance: «зонтик: ... последний звонок 13.11 ...».

Drives a REAL HostRig call (the same ``helpers_s6_fault.HostRig`` the registry function tests use) to prove the controller path the umbrella relies on is alive: the call journal must write a duplex row whose verdict is full or half (not 'unknown').
Red now: the duplex row is still written with ``verdict: 'unknown'`` because the ``_duplex_verdict`` helper is never called on the row that ``call_trace`` writes.
"""
import json
from pathlib import Path

import pytest

import helpers_s6_fault as H


def test_the_umbrella_drives_a_real_call(tmp_path, monkeypatch):
    """Acceptance: «последний звонок 13.11» — the call path the umbrella relies on is alive: one real HostRig call (the same rig the registry function tests use) completes a handshake and the call journal writes a duplex row with a full/half verdict."""
    async def one_call():
        async with H.HostRig(tmp_path, monkeypatch) as host:
            await host.handshake()
            await host.ask(H.DIRECT_QUESTION, tid='u130')
            await host.answer(H.DIRECT_ANSWER, tid='a130')
        return host

    host = H.run(one_call)
    journal_files = sorted((host.home / 'logs' / 'echo_calls').glob('*.jsonl'))
    assert journal_files, 'the real controller wrote no call journal (logs/echo_calls/*.jsonl)'
    rows = [json.loads(line) for line in journal_files[0].read_text(encoding='utf-8').splitlines() if line.strip()]
    duplex = [r for r in rows if r.get('ev') == 'duplex']
    assert duplex, f'the real controller call did not write a duplex row to the journal: {[r.get("ev") for r in rows]}'
    assert duplex[-1].get('verdict') in ('full', 'half'), f'the duplex verdict is missing: {duplex[-1]}'
