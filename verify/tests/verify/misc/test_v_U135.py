"""V U135 (backlog row 1792): transfer into code the donor mechanics from 14.11 (LiveKit Agents, AI Meeting Assistant, end of phrase, local RAG, audio capture).

Acceptance («Готово, когда»): «нет таблицы по 5 донорам (LiveKit, Meeting Assistant, конец фразы, локальный RAG, захват аудио) с коммитом файл:строка или отказом — новая (14.11, из разбора всех сообщений владельца) [уровень 1]».
State: «По каждому донору: коммит в claude/one со ссылкой файл:строка или отказ с причиной; без кода не закрывается».

The row asks for a donor table — one row per donor, each carrying either a commit reference (file:line where the mechanic
was transferred into claude/one) or a refusal (a reason why it was not). Without the code the row does not close.

Drives the REAL controller path (the same ``helpers_s6_fault.HostRig`` the registry umbrella tests use) to prove the
call the donor mechanics must surface in is alive, and checks the «конец фразы» donor's behaviour through a real
``ControlledMedia``: the end-of-phrase intonation mark (``end_intonation`` = 'fall') must be the default, not gated
behind a flag that is 'off' by default. Red now: the donor table file is absent, and ``end_intonation`` resolves to
'off' — the «конец фразы» donor has not been transferred into the default behaviour.
"""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
DONOR_TABLE = ROOT / 'cloud_context' / 'reports' / 'donors-14-11.md'

DONORS = ['LiveKit', 'Meeting Assistant', 'конец фразы', 'локальный RAG', 'захват аудио']


def test_the_donor_table_file_exists_and_is_nonempty():
    """Acceptance: the donor table (the artifact the row names) exists — the source of the 5 donor rows."""
    assert DONOR_TABLE.exists(), f'the donor table is absent: {DONOR_TABLE}'
    content = DONOR_TABLE.read_text(encoding='utf-8')
    assert content.strip(), f'the donor table is empty: {DONOR_TABLE}'


def test_the_donor_table_names_all_five_donors():
    """Acceptance: the table names all 5 donors (LiveKit, Meeting Assistant, конец фразы, локальный RAG, захват аудио)."""
    assert DONOR_TABLE.exists(), f'the donor table is absent: {DONOR_TABLE}'
    content = DONOR_TABLE.read_text(encoding='utf-8')
    for donor in DONORS:
        assert donor in content, f'the donor table does not name donor {donor!r}'


def test_each_donor_has_a_commit_or_a_refusal():
    """Acceptance: «коммит файл:строка или отказ с причиной» — every donor row carries either a file:line reference or a refusal reason."""
    assert DONOR_TABLE.exists(), f'the donor table is absent: {DONOR_TABLE}'
    content = DONOR_TABLE.read_text(encoding='utf-8')
    lines = [ln for ln in content.splitlines() if ln.strip() and not ln.strip().startswith('#')]
    assert len(lines) >= 5, f'the donor table has {len(lines)} data rows, expected at least 5'
    for donor in DONORS:
        donor_line = next((ln for ln in lines if donor in ln), None)
        assert donor_line is not None, f'no row names donor {donor!r}'
        has_commit = ':' in donor_line and any(c.isdigit() for c in donor_line.split(':')[-1][:4])
        has_refusal = any(w in donor_line.lower() for w in ('отказ', 'refus', 'не перенес', 'не сделано', 'причина'))
        assert has_commit or has_refusal, f'donor {donor!r} row has neither a file:line commit nor a refusal reason: {donor_line!r}'


def test_the_controller_path_is_alive(tmp_path, monkeypatch):
    """Acceptance: the call the donor mechanics must surface in is alive — one real HostRig call completes a handshake,
    asks and answers, and the call journal writes a duplex row."""
    import helpers_s6_fault as H

    async def one_call():
        async with H.HostRig(tmp_path, monkeypatch) as host:
            await host.handshake()
            await host.ask(H.DIRECT_QUESTION, tid='u135')
            await host.answer(H.DIRECT_ANSWER, tid='a135')
        return host

    host = H.run(one_call)
    journal_files = sorted((host.home / 'logs' / 'echo_calls').glob('*.jsonl'))
    assert journal_files, 'the real controller wrote no call journal (logs/echo_calls/*.jsonl)'
    rows = [json.loads(line) for line in journal_files[0].read_text(encoding='utf-8').splitlines() if line.strip()]
    duplex = [r for r in rows if r.get('ev') == 'duplex']
    assert duplex, f'the real controller call did not write a duplex row to the journal: {[r.get("ev") for r in rows]}'


def test_the_end_of_phrase_donor_is_active_by_default():
    """Acceptance: «конец фразы» donor transferred — the end-of-phrase intonation mark must be the DEFAULT behaviour,
    not gated behind a flag that is 'off' by default. The «конец фразы» donor (end of phrase by intonation fall, not a
    stop word) is ``end_intonation``='fall'. On the base the default is 'off': the donor has not been transferred into
    the default behaviour."""
    from echo_sync.settings import resolve
    got = resolve({}).get('end_intonation')
    assert got == 'fall', f'the end-of-phrase donor is not the default: end_intonation resolves to {got!r}, expected "fall"'
