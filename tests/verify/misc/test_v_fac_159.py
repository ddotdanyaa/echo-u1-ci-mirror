"""fac-159: «Проверка» карточки называет будущие tests/verify/<кат>/test_v_*.py, которых ещё нет в дереве; модель писала
тест-обёртку (import / subprocess) на несуществующий файл, и такой прогон краснеет без изменения кода — доля неудач
tests_red_or_no_diff из-за ссылки на несуществующий тест (корень 7 из 8 неудач).

Приёмка: «на живых исполнителях новой версии: доля неудач tests_red_or_no_diff из-за ссылки на несуществующий тест = 0».
Реальный хост — tools.gate.run_gate (страж, гоняющий pytest на выкладке): ссылка на ещё не написанный страж-тест обязана не
давать красный (собирать нечего — это не провал поведения), а registry-чек (tools.gate.registry.check_registry) не считать
backticked tests/verify/...-путь, которого нет в дереве, за missing_path. Настоящий падающий тест при этом обязан по-прежнему
давать красный — проверка остаётся проверкой. Красный: run_gate отдаёт pytest_code 4 / verdict red для несуществующего пути, а
check_registry помечает будущий tests/verify/...-путь как missing_path."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from tools.gate.run_gate import main as run_gate_main      # noqa: E402
from tools.gate.registry import check_registry             # noqa: E402

FUTURE = 'tests/verify/misc/test_v_fac_999.py'              # страж, который карточка называет до того, как он написан


def _gate(*paths, lock, timeout=120):
    args = ['--lock', str(lock), '--wait', '0.5']
    if paths:
        args += ['--', *paths]
    r = subprocess.run([sys.executable, str(ROOT / 'tools/gate/run_gate.py'), *args],
                       capture_output=True, text=True, cwd=str(ROOT), timeout=timeout)
    try:
        verdict = json.loads(r.stdout.splitlines()[-1]) if r.stdout.strip() else {}
    except (json.JSONDecodeError, IndexError):
        verdict = {}
    return r, verdict


def test_a_reference_to_a_not_yet_written_guard_test_does_not_turn_the_gate_red(tmp_path):
    """Acceptance (gate facet): «доля неудач tests_red_or_no_diff из-за ссылки на несуществующий тест = 0». A card names its future
    guard test (tests/verify/<cat>/test_v_*.py) before the file exists. Running the real gate on that reference must not be red:
    there is nothing to collect and that is not a behaviour failure. RED today: run_gate hands the non-existent file to pytest,
    pytest answers code 4 (file not found), and run_gate reports verdict 'red'."""
    lock = tmp_path / 'slot.lock'
    path = ROOT / FUTURE
    assert not path.exists(), f'{path} must not exist for this test (it is the future guard test the card names)'
    r, verdict = _gate(str(path), lock=lock)
    is_red = (r.returncode != 0) or (isinstance(verdict, dict) and verdict.get('verdict') == 'red')
    assert not is_red, (
        f'a reference to a not-yet-written guard test must not turn the gate red: pytest_code={verdict.get("pytest_code") if isinstance(verdict, dict) else None}, '
        f'rc={r.returncode}, verdict={verdict.get("verdict") if isinstance(verdict, dict) else verdict}'
    )


def test_a_genuinely_failing_existing_test_is_still_red(tmp_path):
    """Acceptance (gate facet): the gate stays a real check. A test file that exists and fails must still be red — the tolerance is
    only for non-existent references, not for real failures."""
    lock = tmp_path / 'slot.lock'
    f = tmp_path / 'test_fails.py'
    f.write_text('def test_f(): assert 0\n', encoding='utf-8')
    r, verdict = _gate(str(f), lock=lock)
    assert r.returncode != 0, 'a genuinely failing existing test must make the gate red'


def test_the_registry_check_does_not_flag_a_future_tests_verify_guard_path(tmp_path):
    """Acceptance (registry facet, same root cause): «Проверка» карточки names the future guard path in tests/verify/.... The
    registry check must not count a backticked tests/verify/ path that is not yet in the tree as missing_path. RED today:
    check_registry flags every backticked path absent from the tree, so the future guard test is a missing_path."""
    reg = tmp_path / 'REG.md'
    reg.write_text('| fac-999 | P0 |\nПроверка стража: `' + FUTURE + '` назван в карточке, файла ещё нет в дереве.\n', encoding='utf-8')
    missing = {q['what'] for q in check_registry(str(reg), str(ROOT)) if q['kind'] == 'missing_path'}
    assert FUTURE not in missing, f'the future guard test must not be a missing_path: {sorted(missing)}'


def test_the_fraction_of_missing_paths_pointing_at_tests_verify_is_zero(tmp_path):
    """Acceptance, as the fraction named in the row: among the missing_path problems the registry reports, the share that point at
    a future tests/verify/ guard test must be 0. RED today: the only missing_path is the future guard test, so the share is 1."""
    reg = tmp_path / 'REG.md'
    reg.write_text('| fac-999 | P0 |\nПроверка: `' + FUTURE + '` назван в приёмке.\n', encoding='utf-8')
    problems = check_registry(str(reg), str(ROOT))
    missing = [q for q in problems if q['kind'] == 'missing_path']
    verify_refs = [q for q in missing if q['what'].startswith('tests/verify/')]
    fraction = len(verify_refs) / max(1, len(missing))
    assert fraction == 0.0, (
        f'the fraction of missing_path problems that reference a future tests/verify/ guard test is {fraction}, not 0: {[q["what"] for q in verify_refs]}'
    )
