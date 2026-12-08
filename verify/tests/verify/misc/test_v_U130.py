"""V U130 (backlog row 1787): the umbrella — the registry's 96 functions, 48 of them working; the call path alive (the last call 13.11); the audit of the mechanics 4 of 16 accepted; the umbrella closes by the results of U94/U95/U111.

Acceptance: «зонтик: из 96 функций работают 48, последний звонок 13.11, аудит механик принято 4 из 16; закрывается итогом U94/U95/U111».

Drives the REAL ``tools.function_count`` (the real counting rule) against the registry file the row names, and a REAL HostRig call (the same ``helpers_s6_fault.HostRig`` the registry function tests use) to prove the controller path the umbrella relies on is alive.
Red now: the registry file is absent (every count is 0), the registry_proof directory is missing, and no call journal is written. Not run on the laptop.
"""
import io
import json
import contextlib
from pathlib import Path

import pytest

from tools import function_count as F

ROOT = Path(__file__).resolve().parents[3]
REGISTRY = ROOT / '05_WORK' / 'РЕЕСТР_ФУНКЦИЙ.md'
REGISTRY_DIR = ROOT / 'tests' / 'registry'
PROOF_DIR = REGISTRY_DIR / 'registry_proof'

EXPECTED_TOTAL = 96
EXPECTED_WORKS = 48


def _count_registry():
    """Run the real counter on the registry file if it exists, otherwise return zeros."""
    if REGISTRY.exists():
        text = REGISTRY.read_text(encoding='utf-8')
        return F.count(text)
    return {'total': 0, 'works': 0, 'tried': 0, 'in_branch': 0, 'confirmed': 0,
            'by_status': {}, 'unmarked': 0, 'duplicate_ids': 0,
            'summary_total': None, 'summary_agrees': False}


def _registry_test_files():
    """The test_fn_*.py files actually present in tests/registry."""
    return sorted(REGISTRY_DIR.glob('test_fn_*.py')) if REGISTRY_DIR.exists() else []


def _proof_records():
    """The <номер>.json records in tests/registry/registry_proof."""
    return sorted(PROOF_DIR.glob('*.json')) if PROOF_DIR.exists() else []


def test_the_registry_file_exists_and_is_nonempty():
    """Acceptance: the registry file 05_WORK/РЕЕСТР_ФУНКЦИЙ.md exists — the source of the 96 functions the umbrella counts."""
    assert REGISTRY.exists(), f'the registry file is absent: {REGISTRY}'
    content = REGISTRY.read_text(encoding='utf-8')
    assert content.strip(), f'the registry file is empty: {REGISTRY}'


def test_the_umbrella_counts_96_functions_and_48_works():
    """Acceptance: «из 96 функций работают 48» — the real counter reports 96 rows and 48 working in the registry."""
    got = _count_registry()
    assert got['total'] == EXPECTED_TOTAL, f'the script counts {got["total"]} functions, expected {EXPECTED_TOTAL}'
    assert got['works'] == EXPECTED_WORKS, f'the script counts {got["works"]} working functions, expected {EXPECTED_WORKS}'


def test_the_umbrella_closes_on_u95_registry_counts(tmp_path):
    """Acceptance: «закрывается итогом U95» — the same numbers U95 asserts (96 total, 48 works, 22 off, 8 not done, 7 broken, 6 in branch, 5 in shadow) hold in the registry."""
    got = _count_registry()
    assert got['total'] == 96, f'the script counts {got["total"]} functions, expected 96'
    assert got['works'] == 48, f'the script counts {got["works"]} working functions, expected 48'
    assert got['by_status'].get('ВЫКЛЮЧЕНО', 0) == 22, f'the script counts {got["by_status"].get("ВЫКЛЮЧЕНО", 0)} turned-off, expected 22'
    assert got['by_status'].get('НЕ СДЕЛАНО', 0) == 8, f'the script counts {got["by_status"].get("НЕ СДЕЛАНО", 0)} not-done, expected 8'
    assert got['by_status'].get('СЛОМАНО', 0) == 7, f'the script counts {got["by_status"].get("СЛОМАНО", 0)} broken, expected 7'
    assert got['in_branch'] == 6, f'the script counts {got["in_branch"]} in-branch, expected 6'
    assert got['by_status'].get('В ТЕНИ', 0) == 5, f'the script counts {got["by_status"].get("В ТЕНИ", 0)} in-shadow, expected 5'


def test_the_umbrella_closes_on_u111_registry_tests_and_proof(tmp_path):
    """Acceptance: «закрывается итогом U111» — tests/registry holds 96 test_fn files and registry_proof holds 96 records."""
    files = _registry_test_files()
    assert len(files) == EXPECTED_TOTAL, f'expected {EXPECTED_TOTAL} test_fn files in tests/registry, found {len(files)}'
    records = _proof_records()
    assert len(records) == EXPECTED_TOTAL, f'expected {EXPECTED_TOTAL} registry_proof records, found {len(records)}'


def test_the_umbrella_drives_a_real_call(tmp_path, monkeypatch):
    """Acceptance: «последний звонок 13.11» — the call path the umbrella relies on is alive: one real HostRig call (the same rig the registry function tests use) completes a handshake and the call journal writes a duplex row."""
    import helpers_s6_fault as H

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
