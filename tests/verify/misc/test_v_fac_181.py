"""fac-181: провалы исполнителя с одной попытки — worker_failed → attempts_exhausted (stub_code, breaks_fast_tests, breaks_keep_green); метка mswea_skip:test_not_runnable pytest_rc=1 неверна — rc=1 значит «тесты упали», это предметный отказ, его берёт mini-swe-agent, а не триаж.

Приёмка (из формулировки строки): когда pytest возвращает rc=1 (тесты упали), результат обязан классифицироваться как «failed» (предметный отказ), а НЕ как «test_not_runnable» (тест не запускался). rc=5 (no tests collected) — вот это «not_runnable». Классификация обязана различать «тесты упали» (rc=1) и «тест не запускался» (rc=5): у первого в результате обязаны быть failed>=1 и runnable=True, у второго — failed=0 и runnable=False.

Тест гонит НАСТОЯЩИЙ хост: tools.gate.run_gate.summarize — реальный разбор вывода pytest (и сам pytest как subprocess на временном файле). Проверяет ПОВЕДЕНИЕ из приёмки: классификация результата, а не текст исходника. Красный на текущем коде: summarize возвращает только счётчики (passed/failed/...) без поля runnable — assert на runnable=True падает (KeyError → .get), и rc=5 даёт failed=0, но runnable тоже не заполнено."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from tools.gate.run_gate import summarize        # noqa: E402 — the real pytest-output parser


def _run_pytest_on(test_source):
    """Write *test_source* to a temp file, run the real pytest -q on it, return (returncode, stdout)."""
    tmp = tempfile.mkdtemp()
    test_file = Path(tmp) / 'test_temp_fac_181.py'
    test_file.write_text(test_source, encoding='utf-8')
    proc = subprocess.run([sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', str(test_file)],
                          capture_output=True, text=True, timeout=30)
    return proc.returncode, proc.stdout


def test_rc1_is_classified_as_failed_not_not_runnable():
    """Acceptance: «rc=1 значит „тесты упали“, это предметный отказ». A real pytest run that returns rc=1 (one failing test)
    must be classified as FAILED: the summary must show failed>=1 (the tests ran and fell), and the result must be marked
    runnable=True (the test WAS runnable — it ran and failed). RED today: summarize returns no 'runnable' field at all."""
    rc, out = _run_pytest_on('def test_fails(): assert False\n')
    assert rc == 1, f'the fixture test must fail (rc=1), got rc={rc}'
    counts = summarize(out)
    assert counts['failed'] >= 1, f'pytest -q on a failing test must report failed>=1 in the summary, got {counts}'
    # the classification must mark this result as runnable (the test ran and fell — it was NOT "not runnable")
    assert counts.get('runnable', False) is True, (
        f'rc=1 (tests failed) must be classified runnable=True (the test ran and fell); '
        f'summarize returned {counts}'
    )


def test_rc5_is_classified_as_not_runnable():
    """Acceptance: «test_not_runnable» belongs to rc=5 (no tests collected), NOT to rc=1. A real pytest run that returns
    rc=5 (empty test file, nothing collected) must be classified as NOT runnable: failed=0 and runnable=False."""
    rc, out = _run_pytest_on('# no tests here\n')
    assert rc == 5, f'the empty fixture must give rc=5 (no tests collected), got rc={rc}'
    counts = summarize(out)
    assert counts['failed'] == 0, f'an empty test file must report failed=0, got {counts}'
    assert counts.get('runnable', True) is False, (
        f'rc=5 (no tests collected) must be classified runnable=False (nothing ran); '
        f'summarize returned {counts}'
    )


def test_the_gate_distinguishes_failed_from_not_runnable_in_its_verdict():
    """Acceptance: the gate's JSON verdict line must carry a runnable flag so the label mswea_skip:test_not_runnable is
    applied only when runnable=False, never when rc=1. RED today: the gate prints no runnable field."""
    rc, out = _run_pytest_on('def test_fails(): assert False\n')
    assert rc == 1
    counts = summarize(out)
    # the full verdict dict that the gate prints must include 'runnable'
    verdict = {**counts, 'pytest_code': rc, 'verdict': 'red' if rc != 0 else 'green'}
    assert 'runnable' in verdict, (
        f'the gate verdict must carry a "runnable" field to distinguish "tests fell" (rc=1) from "not runnable" (rc=5); '
        f'verdict keys: {sorted(verdict)}'
    )
    assert verdict['runnable'] is True, f'rc=1 must be runnable=True, got runnable={verdict["runnable"]!r}'
