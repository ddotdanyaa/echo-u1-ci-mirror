"""V U95 (backlog row 1748): the function registry counts — the script counts 96 functions: 48 works, 22 off, 8 not done, 7 broken, 6 in branch, 5 in shadow; the 22 turned-off rows have no return-condition analysis.

Acceptance: «скриптом 96 функций: работает 48, выкл. 22, не сделано 8, сломано 7, в ветке 6, в тени 5; нет разбора 22 выключенных с условием возврата».
Drives the real ``tools.function_count`` (the real counting rule from the repo) against the registry file the row names (``05_WORK/РЕЕСТР_ФУНКЦИЙ.md`` under the product root).
Red now: the registry file is absent — every count is 0 and the numbers do not match the acceptance. Not run on the laptop.
"""
import io
import json
import contextlib
from pathlib import Path

import pytest

from tools import function_count as F

# The registry file the row names: 05_WORK/РЕЕСТР_ФУНКЦИЙ.md (product root = the 'one' checkout).
ROOT = Path(__file__).resolve().parents[3]
REGISTRY = ROOT / '05_WORK' / 'РЕЕСТР_ФУНКЦИЙ.md'

# The acceptance numbers (row U95, сверка 06.12).
EXPECTED_TOTAL = 96
EXPECTED_WORKS = 48
EXPECTED_OFF = 22        # ВЫКЛЮЧЕНО
EXPECTED_NOT_DONE = 8    # НЕ СДЕЛАНО
EXPECTED_BROKEN = 7      # СЛОМАНО
EXPECTED_IN_BRANCH = 6   # ТОЛЬКО В ВЕТКЕ
EXPECTED_IN_SHADOW = 5   # В ТЕНИ
EXPECTED_UNMARKED = 0


def _count_registry():
    """Run the real counter on the registry file if it exists, otherwise return zeros."""
    if REGISTRY.exists():
        text = REGISTRY.read_text(encoding='utf-8')
        return F.count(text)
    return {'total': 0, 'works': 0, 'tried': 0, 'in_branch': 0, 'confirmed': 0,
            'by_status': {}, 'unmarked': 0, 'duplicate_ids': 0,
            'summary_total': None, 'summary_agrees': False}


def _run_main(tmp_path):
    """Run the real script's main() on the registry (or an empty file) and return the parsed JSON line."""
    target = REGISTRY if REGISTRY.exists() else tmp_path / 'empty_registry.md'
    if not target.exists():
        target.write_text('', encoding='utf-8')
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        F.main([str(target), '--date', '2026-12-06'])
    out = buf.getvalue().strip()
    if out:
        return json.loads(out.splitlines()[0])
    return {}


def test_the_registry_file_exists():
    """Acceptance: the registry file 05_WORK/РЕЕСТР_ФУНКЦИЙ.md exists and is non-empty."""
    assert REGISTRY.exists(), f'the registry file is absent: {REGISTRY}'
    content = REGISTRY.read_text(encoding='utf-8')
    assert content.strip(), f'the registry file is empty: {REGISTRY}'


def test_the_script_counts_96_functions():
    """Acceptance: «скриптом 96 функций» — the real counter reports 96 rows in the registry."""
    got = _count_registry()
    assert got['total'] == EXPECTED_TOTAL, f'the script counts {got["total"]} functions, expected {EXPECTED_TOTAL}'


def test_the_script_counts_48_works():
    """Acceptance: «работает 48»."""
    got = _count_registry()
    assert got['works'] == EXPECTED_WORKS, f'the script counts {got["works"]} working functions, expected {EXPECTED_WORKS}'


def test_the_script_counts_22_off():
    """Acceptance: «выкл. 22» — the ВЫКЛЮЧЕНО rows."""
    got = _count_registry()
    off = got['by_status'].get('ВЫКЛЮЧЕНО', 0)
    assert off == EXPECTED_OFF, f'the script counts {off} turned-off functions, expected {EXPECTED_OFF}'


def test_the_script_counts_8_not_done():
    """Acceptance: «не сделано 8»."""
    got = _count_registry()
    nd = got['by_status'].get('НЕ СДЕЛАНО', 0)
    assert nd == EXPECTED_NOT_DONE, f'the script counts {nd} not-done functions, expected {EXPECTED_NOT_DONE}'


def test_the_script_counts_7_broken():
    """Acceptance: «сломано 7»."""
    got = _count_registry()
    br = got['by_status'].get('СЛОМАНО', 0)
    assert br == EXPECTED_BROKEN, f'the script counts {br} broken functions, expected {EXPECTED_BROKEN}'


def test_the_script_counts_6_in_branch():
    """Acceptance: «в ветке 6»."""
    got = _count_registry()
    assert got['in_branch'] == EXPECTED_IN_BRANCH, f'the script counts {got["in_branch"]} in-branch functions, expected {EXPECTED_IN_BRANCH}'


def test_the_script_counts_5_in_shadow():
    """Acceptance: «в тени 5»."""
    got = _count_registry()
    shadow = got['by_status'].get('В ТЕНИ', 0)
    assert shadow == EXPECTED_IN_SHADOW, f'the script counts {shadow} in-shadow functions, expected {EXPECTED_IN_SHADOW}'


def test_the_script_reports_zero_unmarked():
    """Acceptance: a row of another status is unmarked (must be 0)."""
    got = _count_registry()
    assert got['unmarked'] == EXPECTED_UNMARKED, f'the script reports {got["unmarked"]} unmarked rows, expected {EXPECTED_UNMARKED}'


def test_the_script_main_prints_one_json_line(tmp_path):
    """The real script main() prints exactly one JSON line with the source name and the total."""
    data = _run_main(tmp_path)
    assert 'source' in data, 'the script output must name the source file'
    assert 'total' in data, 'the script output must carry the total count'
    assert data.get('total') == EXPECTED_TOTAL, f'the script reports total {data.get("total")}, expected {EXPECTED_TOTAL}'
