"""V U111 (backlog row 1768): the executable registry — one test per each of the 96 functions, run through the real controller, with a registry_proof record for each.

Acceptance: «добить тесты на недостающие функции реестра и записи registry_proof». The registry (05_WORK/РЕЕСТР_ФУНКЦИЙ.md) names 96 functions;
tests/registry must hold one test_fn_* file per function (96 files), each driven through the real ``controlled_host.serve`` (the same
HostRig the registry tests already use), and tests/registry/registry_proof must hold one <номер>.json record per function.

Drives the REAL ``tools.function_count`` (the real counting rule) against the registry file the row names, and a REAL HostRig call
(the same ``helpers_s6_fault.HostRig`` the registry function tests use) to prove the controller path the tests rely on is alive.
Red now: the registry file is absent (every count is 0), only 85 test_fn files exist, and the registry_proof directory is missing.
Not run on the laptop.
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
    """Acceptance: the registry file 05_WORK/РЕЕСТР_ФУНКЦИЙ.md exists — the source of the 96 functions."""
    assert REGISTRY.exists(), f'the registry file is absent: {REGISTRY}'
    content = REGISTRY.read_text(encoding='utf-8')
    assert content.strip(), f'the registry file is empty: {REGISTRY}'


def test_the_script_counts_96_functions_in_the_registry():
    """Acceptance: the real counter reports 96 rows in the registry (the «96 функций» the row names)."""
    got = _count_registry()
    assert got['total'] == EXPECTED_TOTAL, f'the script counts {got["total"]} functions, expected {EXPECTED_TOTAL}'


def test_tests_registry_holds_one_test_file_per_function():
    """Acceptance: «тест на каждую из 96 функций» — tests/registry holds 96 test_fn_*.py files (one per function, through the real controller)."""
    files = _registry_test_files()
    assert len(files) == EXPECTED_TOTAL, f'expected {EXPECTED_TOTAL} test_fn files in tests/registry, found {len(files)}'


def test_registry_proof_holds_one_record_per_function():
    """Acceptance: «запись registry_proof/<номер>.json» — tests/registry/registry_proof holds one JSON record per function."""
    records = _proof_records()
    assert len(records) == EXPECTED_TOTAL, f'expected {EXPECTED_TOTAL} registry_proof records, found {len(records)}'
    for rec in records:
        data = json.loads(rec.read_text(encoding='utf-8'))
        assert 'function' in data, f'proof record {rec.name} has no "function" field'
        assert 'verdict' in data, f'proof record {rec.name} has no "verdict" field'


def test_a_registry_function_test_drives_the_real_controller(tmp_path, monkeypatch):
    """Acceptance: «один тест через настоящий контроллер» — the registry function tests run through the real ``controlled_host.serve``.
    Prove the controller path is alive: one real HostRig call (the same rig the test_fn_* files use) completes a handshake and
    the call journal writes a duplex row — the behaviour the registry tests assert on."""
    import helpers_s6_fault as H

    async def one_call():
        async with H.HostRig(tmp_path, monkeypatch) as host:
            await host.handshake()
            await host.ask(H.DIRECT_QUESTION, tid='u111')
            await host.answer(H.DIRECT_ANSWER, tid='a111')
        return host

    host = H.run(one_call)
    journal_files = sorted((host.home / 'logs' / 'echo_calls').glob('*.jsonl'))
    assert journal_files, 'the real controller wrote no call journal (logs/echo_calls/*.jsonl)'
    rows = [json.loads(line) for line in journal_files[0].read_text(encoding='utf-8').splitlines() if line.strip()]
    duplex = [r for r in rows if r.get('ev') == 'duplex']
    assert duplex, f'the real controller call did not write a duplex row to the journal: {[r.get("ev") for r in rows]}'
    assert duplex[-1].get('verdict') in ('full', 'half'), f'the duplex verdict is missing: {duplex[-1]}'
