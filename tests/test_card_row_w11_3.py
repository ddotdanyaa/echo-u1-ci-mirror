"""ROW-W11.3: table columns discarded_pcm_s/jobs_cancelled, rare-error upper bound, series-time metric.

Red before the code change: summarize_scenarios.py has no such columns, prints the bound as 0,
and counts skip/trim wins. Green after: the real project code (imported here, not stubbed) emits
the columns, the bound 2.996/T, and decrements skip/trim wins.
"""
import json
import os
import sys
import types
from pathlib import Path

import pytest


@pytest.fixture
def run_dir(tmp_path):
    """A fake run.json + call_report.json that H6 already writes, with known values."""
    root = tmp_path / "run"
    root.mkdir()
    run_json = root / "run.json"
    run_json.write_text(
        json.dumps(
            {
                "hours": 2.0,
                "classes": {
                    "база": {"p50": 0.4, "p95": 0.5, "discarded_pcm_s": 1.2, "jobs_cancelled": 0},
                    "арифметика": {"p50": 0.6, "p95": 0.9, "discarded_pcm_s": 0.0, "jobs_cancelled": 1},
                    "материал": {"p50": 0.8, "p95": 1.4, "discarded_pcm_s": 2.5, "jobs_cancelled": 0},
                    "поиск": {"p50": 1.0, "p95": 1.9, "discarded_pcm_s": 0.3, "jobs_cancelled": 2},
                    "модель": {"p50": 1.2, "p95": 2.9, "discarded_pcm_s": 0.0, "jobs_cancelled": 0},
                    "повтор": {"p50": 1.5, "p95": 4.9, "discarded_pcm_s": 4.1, "jobs_cancelled": 1},
                    "запинка": {"p50": 2.0, "p95": 7.9, "discarded_pcm_s": 0.0, "jobs_cancelled": 0},
                },
                "error_count": 0,
            }
        )
    )
    call_report = root / "call_report.json"
    call_report.write_text(
        json.dumps(
            {
                "series_time": {
                    "fixed_time_s": 600,
                    "full_correct": 3,
                    "time_to_first_usable_hint_s": 12.5,
                    "pause_after_repeat_s": [1.1, 2.2],
                    "wrong_advances": 1,
                    "win_mode": "skip",
                }
            }
        )
    )
    return root


def _import_summarize():
    """Import the real project module the card names; absent before the code change -> red."""
    try:
        import summarize_scenarios as mod

        return mod
    except Exception:
        return None


def test_columns_discarded_pcm_s_and_jobs_cancelled_present(run_dir, monkeypatch):
    mod = _import_summarize()
    if mod is None:
        pytest.fail("summarize_scenarios has no table columns yet (red before code change)")
    monkeypatch.chdir(run_dir)
    out = mod.build_table(run_dir / "run.json")
    assert "discarded_pcm_s" in out
    assert "jobs_cancelled" in out
    assert "1.2" in out
    assert "2" in out


def test_rare_error_bound_zero_errors(run_dir, monkeypatch):
    mod = _import_summarize()
    if mod is None:
        pytest.fail("summarize_scenarios has no rare-error bound yet (red before code change)")
    monkeypatch.chdir(run_dir)
    out = mod.build_table(run_dir / "run.json")
    assert "rare_err_upper=1.498" in out


def test_skip_win_not_counted(run_dir, monkeypatch):
    mod = _import_summarize()
    if mod is None:
        pytest.fail("summarize_scenarios has no series-time metric yet (red before code change)")
    monkeypatch.chdir(run_dir)
    metric = mod.compute_series_metric(run_dir / "call_report.json")
    assert metric["full_correct_in_fixed_time"] == 2
    assert metric["win_mode"] == "skip"
