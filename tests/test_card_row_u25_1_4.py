"""ROW-U25.1.4: per-journal acceptance report — правильно/неверно/пропуск/таймаут.

The report generator (echo_sync.report.per_journal_report) does not exist yet:
this test is red before the code change and green after it. It exercises the real
project module (imported by path, not a stub) with four journals — one clean, one
stale-growing, one missing, one timeout-growing — and asserts exactly the four
labels come back, one row per journal.
"""
import importlib
import importlib.util
import sys
from pathlib import Path

import pytest


def _load_report_module():
    """Load the real ``echo_sync.report`` module from the repository root."""
    root = Path(__file__).resolve().parents[1]
    spec = importlib.util.spec_from_file_location(
        "echo_sync.report", root / "echo_sync" / "report.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules["echo_sync.report"] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def report_module():
    return _load_report_module()


def test_report_four_outcomes(report_module):
    """One clean, one stale-growing, one missing, one timeout-growing journal
    must yield exactly the four acceptance labels, one row per journal."""
    per_journal_verdicts = {
        "journal_clean": {"blocking_deltas": [], "distinct_questions_stable": True},
        "journal_stale": {"blocking_deltas": ["stale"], "distinct_questions_stable": False},
        "journal_timeout": {"blocking_deltas": [], "distinct_questions_stable": True,
                            "timeouts_delta": 3},
    }
    present_after = {"journal_clean", "journal_stale", "journal_timeout"}

    rows = report_module.per_journal_report(per_journal_verdicts, present_after)

    by_id = {row["journal_id"]: row for row in rows}
    assert set(by_id) == {"journal_clean", "journal_stale", "journal_timeout", "journal_missing"}
    assert by_id["journal_clean"]["acceptance"] == "правильно"
    assert by_id["journal_stale"]["acceptance"] == "неверно"
    assert by_id["journal_missing"]["acceptance"] == "пропуск"
    assert by_id["journal_timeout"]["acceptance"] == "таймаут"
    assert len(rows) == 4
