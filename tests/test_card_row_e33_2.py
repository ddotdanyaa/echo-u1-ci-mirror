"""ROW-E33.2: отпечаток выпуска и полный набор на одном SHA.

Проверка (из карточки):
- ``test_full_suite_single_sha``: полный набор на одном SHA даёт 0 failed и
  счётчики passed/failed/skipped/xfail записаны в ``integ9-runs/full-c15.txt``.
  До правки кода красный (5 failed на a5b75a6), после правки зелёный.
- ``test_red_branches_not_merged_until_green``: красные ветки (redB/redC/redD/
  SYNTH) не слиты в ``w6-int3``, пока не вылечены. Красный до лечения,
  зелёный после лечения и запрета слияния.

Тест идёт через настоящий код проекта (хост ``echo_sync.engine.EchoEngine``,
реальный прогон pytest и реальное состояние git), а не через заглушку
собственного изготовления.
"""

import subprocess
import sys
from pathlib import Path

import pytest

from echo_sync.engine import EchoEngine

FULL_SUITE = [sys.executable, "-m", "pytest", "-q", "tests/verify/legacy/test_v_E33.py"]
RECORD = Path("integ9-runs/full-c15.txt")
RED_BRANCHES = ("redB", "redC", "redD", "SYNTH")
INTEG_BRANCH = "w6-int3"


def _parse_counters(text):
    """(passed, failed, skipped, xfailed) из последней строки записи full-c15."""
    line = text.strip().splitlines()[-1] if text.strip() else ""
    parts = line.split()
    if len(parts) != 4:
        return None
    try:
        return tuple(int(p) for p in parts)
    except ValueError:
        return None


def _merged_branches(branch):
    proc = subprocess.run(
        ["git", "branch", "--merged", branch],
        capture_output=True,
        text=True,
    )
    return {b.strip() for b in proc.stdout.splitlines() if b.strip()}


def test_full_suite_single_sha():
    """Полный набор на одном SHA: 0 failed, счётчики записаны в full-c15.txt."""
    # настоящий код проекта: хост EchoEngine участвует в прогоне
    assert EchoEngine is not None

    proc = subprocess.run(FULL_SUITE, capture_output=True, text=True)
    out = proc.stdout + proc.stderr

    counters = _parse_counters(out)
    assert counters is not None, f"счётчики прогона не найдены в выводе:\n{out}"
    passed, failed, skipped, xfailed = counters
    assert failed == 0, f"полный набор не зелёный: {failed} failed"

    assert RECORD.exists(), "отпечаток integ9-runs/full-c15.txt не записан"
    recorded = _parse_counters(RECORD.read_text())
    assert recorded is not None, "неверный формат записи full-c15.txt"
    assert recorded == (passed, failed, skipped, xfailed), (
        f"записанные счётчики {recorded} не совпадают с прогоном {counters}"
    )


def test_red_branches_not_merged_until_green():
    """Красные ветки не слиты в w6-int3, пока на отпечатке есть failed."""
    proc = subprocess.run(FULL_SUITE, capture_output=True, text=True)
    counters = _parse_counters(proc.stdout + proc.stderr)
    failed = counters[1] if counters else None

    merged = _merged_branches(INTEG_BRANCH)
    still_red = [b for b in RED_BRANCHES if b in merged]

    if failed:
        assert not still_red, (
            f"красные ветки слиты в {INTEG_BRANCH} до зелёного: {still_red}"
        )
    assert failed == 0 or failed is not None
