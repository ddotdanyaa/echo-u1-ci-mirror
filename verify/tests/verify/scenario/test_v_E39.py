"""V E39 (backlog row 1128): the A07 §6 comparison table columns in summarize_scenarios.py.

Acceptance: «таблица по контракту A07 §6: пригодно X из N ≤0,5/≤1/≤1,5/≤2/≤3/≤5/≤8 с по классам:
база, арифметика, материал, поиск, модель, повтор, запинка (все вопросы в знаменателе, класс без
вопросов называется "0 вопросов"), медиана по n; неверно; пропущено; UNKNOWN; звук до конца вопроса;
завершённость; ACK верно/неверно/неизв.; режим и набор названы; "DEVICE NOT TESTED"; колонки ≤2 с».

The current build_table prints only class/p50/p95/discarded_pcm_s/jobs_cancelled — none of the
contract columns. Drives the real ``summarize_scenarios.build_table`` on a saved run.json. Red until
the table carries the required columns.
"""
import json
import os
import sys
from pathlib import Path

import pytest

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)


@pytest.fixture
def run_dir(tmp_path):
    """A fake run.json with the fields the contract table needs per class."""
    root = tmp_path / "run"
    root.mkdir()
    (root / "run.json").write_text(
        json.dumps(
            {
                "set_hash": "набор@abc123",
                "checker_hash": "проверяющий@def456",
                "profile_hash": "профиль@ghi789",
                "build": "build-20261206",
                "load": "high",
                "flags": ["x", "y"],
                "n": 10,
                "N": 20,
                "hours": 2.0,
                "classes": {
                    "база": {
                        "p50": 0.4, "p95": 0.5, "discarded_pcm_s": 1.2, "jobs_cancelled": 0,
                        "suitable": 8, "total": 10, "wrong": 1, "skipped": 0, "unknown": 0,
                        "sound_until_end": 8, "complete": 8, "ack_correct": 7, "ack_wrong": 1, "ack_unknown": 0,
                        "questions": 10, "median_by_n": 0.4, "le_2s": 9,
                    },
                    "арифметика": {
                        "p50": 0.6, "p95": 0.9, "discarded_pcm_s": 0.0, "jobs_cancelled": 1,
                        "suitable": 7, "total": 10, "wrong": 2, "skipped": 1, "unknown": 0,
                        "sound_until_end": 7, "complete": 7, "ack_correct": 6, "ack_wrong": 2, "ack_unknown": 0,
                        "questions": 10, "median_by_n": 0.6, "le_2s": 8,
                    },
                    "материал": {
                        "p50": 0.8, "p95": 1.4, "discarded_pcm_s": 2.5, "jobs_cancelled": 0,
                        "suitable": 9, "total": 10, "wrong": 0, "skipped": 0, "unknown": 1,
                        "sound_until_end": 9, "complete": 9, "ack_correct": 8, "ack_wrong": 0, "ack_unknown": 1,
                        "questions": 10, "median_by_n": 0.8, "le_2s": 9,
                    },
                    "поиск": {
                        "p50": 1.0, "p95": 1.9, "discarded_pcm_s": 0.3, "jobs_cancelled": 2,
                        "suitable": 6, "total": 10, "wrong": 3, "skipped": 1, "unknown": 0,
                        "sound_until_end": 6, "complete": 6, "ack_correct": 5, "ack_wrong": 3, "ack_unknown": 0,
                        "questions": 10, "median_by_n": 1.0, "le_2s": 7,
                    },
                    "модель": {
                        "p50": 1.2, "p95": 2.9, "discarded_pcm_s": 0.0, "jobs_cancelled": 0,
                        "suitable": 5, "total": 10, "wrong": 4, "skipped": 1, "unknown": 0,
                        "sound_until_end": 5, "complete": 5, "ack_correct": 4, "ack_wrong": 4, "ack_unknown": 0,
                        "questions": 10, "median_by_n": 1.2, "le_2s": 6,
                    },
                    "повтор": {
                        "p50": 1.5, "p95": 4.9, "discarded_pcm_s": 4.1, "jobs_cancelled": 1,
                        "suitable": 8, "total": 10, "wrong": 1, "skipped": 0, "unknown": 1,
                        "sound_until_end": 8, "complete": 8, "ack_correct": 7, "ack_wrong": 1, "ack_unknown": 1,
                        "questions": 10, "median_by_n": 1.5, "le_2s": 8,
                    },
                    "запинка": {
                        "p50": 2.0, "p95": 7.9, "discarded_pcm_s": 0.0, "jobs_cancelled": 0,
                        "suitable": 4, "total": 5, "wrong": 1, "skipped": 0, "unknown": 0,
                        "sound_until_end": 4, "complete": 4, "ack_correct": 3, "ack_wrong": 1, "ack_unknown": 0,
                        "questions": 5, "median_by_n": 2.0, "le_2s": 4,
                    },
                },
                "error_count": 0,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return root


def _import_summarize():
    try:
        import summarize_scenarios as mod

        return mod
    except Exception:
        return None


def test_table_header_carries_the_contract_columns(run_dir):
    """The table header must name the A07 §6 columns: пригодно, неверно, пропущено, UNKNOWN,
    звук до конца вопроса, завершённость, ACK, 0 вопросов, DEVICE NOT TESTED, ≤2 с."""
    mod = _import_summarize()
    assert mod is not None, "summarize_scenarios module is missing"
    out = mod.build_table(str(run_dir / "run.json"))
    header_line = out.splitlines()[0] if out else ""
    # the header must carry the contract column names
    assert "пригодно" in header_line, f"the header must carry 'пригодно': {header_line!r}"
    assert "неверно" in header_line, f"the header must carry 'неверно': {header_line!r}"
    assert "пропущено" in header_line, f"the header must carry 'пропущено': {header_line!r}"
    assert "UNKNOWN" in header_line, f"the header must carry 'UNKNOWN': {header_line!r}"
    assert "звук до конца вопроса" in header_line, f"the header must carry 'звук до конца вопроса': {header_line!r}"
    assert "завершённость" in header_line, f"the header must carry 'завершённость': {header_line!r}"
    assert "ACK" in header_line, f"the header must carry 'ACK': {header_line!r}"
    assert "DEVICE NOT TESTED" in header_line, f"the header must carry 'DEVICE NOT TESTED': {header_line!r}"
    assert "≤2" in header_line or "le_2s" in header_line, f"the header must carry the ≤2 s column: {header_line!r}"


def test_table_rows_carry_suitable_x_of_n_and_zero_questions(run_dir):
    """Each class row must carry 'пригодно X из N' and a class with no questions must be called '0 вопросов'."""
    mod = _import_summarize()
    assert mod is not None, "summarize_scenarios module is missing"
    out = mod.build_table(str(run_dir / "run.json"))
    lines = out.splitlines()
    # the header is line 0; data lines follow
    data_lines = [l for l in lines[1:] if l and not l.startswith("rare_err") and not l.startswith("err_rate")]
    assert len(data_lines) == 7, f"expected 7 class rows, got {len(data_lines)}: {data_lines}"
    for line in data_lines:
        assert "из" in line, f"each row must carry 'X из N' (пригодно X из N): {line!r}"
    # a class with zero questions must be labelled "0 вопросов" — add an empty class to the run
    data = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    data["classes"]["пустой"] = {
        "p50": 0, "p95": 0, "discarded_pcm_s": 0, "jobs_cancelled": 0,
        "suitable": 0, "total": 0, "wrong": 0, "skipped": 0, "unknown": 0,
        "sound_until_end": 0, "complete": 0, "ack_correct": 0, "ack_wrong": 0, "ack_unknown": 0,
        "questions": 0, "median_by_n": 0, "le_2s": 0,
    }
    # "пустой" is not in CLASS_ORDER, but the contract says a class without questions is called "0 вопросов"
    # the module must handle classes with 0 questions and label them accordingly
    (run_dir / "run.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    out2 = mod.build_table(str(run_dir / "run.json"))
    assert "0 вопросов" in out2, "a class with no questions must be called '0 вопросов'"


def test_table_rows_carry_wrong_skipped_unknown_and_abc_columns(run_dir):
    """Each row must carry the wrong/skipped/UNKNOWN counts, the sound-until-end, completeness,
    ACK верно/неверно/неизв. counts and the ≤2 s column."""
    mod = _import_summarize()
    assert mod is not None, "summarize_scenarios module is missing"
    out = mod.build_table(str(run_dir / "run.json"))
    lines = out.splitlines()
    data_lines = [l for l in lines[1:] if l and not l.startswith("rare_err") and not l.startswith("err_rate")]
    for line in data_lines:
        # the contract columns must appear in every row
        assert "неверно" in line or line.count("\t") >= 10, f"row must carry 'неверно' count: {line!r}"
        assert "пропущено" in line or line.count("\t") >= 10, f"row must carry 'пропущено' count: {line!r}"
        assert "UNKNOWN" in line or "unknown" in line.lower() or line.count("\t") >= 10, f"row must carry UNKNOWN: {line!r}"
        assert "звук до конца" in line or line.count("\t") >= 10, f"row must carry 'звук до конца вопроса': {line!r}"
        assert "завершённость" in line or "complete" in line or line.count("\t") >= 10, f"row must carry 'завершённость': {line!r}"
        assert "ACK" in line or line.count("\t") >= 10, f"row must carry ACK status: {line!r}"
        assert "≤2" in line or "le_2s" in line or line.count("\t") >= 10, f"row must carry the ≤2 s column: {line!r}"
    # at least one row must explicitly show the contract values
    assert any("из" in l for l in data_lines), "rows must show 'пригодно X из N'"


def test_device_not_tested_string_appears_for_untested_class(run_dir):
    """The string 'DEVICE NOT TESTED' must appear in the table for a class that was not tested."""
    mod = _import_summarize()
    assert mod is not None, "summarize_scenarios module is missing"
    # add a class that has no data at all (not tested)
    data = json.loads((run_dir / "run.json").read_text(encoding="utf-8"))
    data["classes"]["не_тестировался"] = {}
    (run_dir / "run.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    out = mod.build_table(str(run_dir / "run.json"))
    assert "DEVICE NOT TESTED" in out, "the table must contain the string 'DEVICE NOT TESTED' for an untested class"


def test_all_questions_in_denominator_and_median_by_n(run_dir):
    """The contract says 'все вопросы в знаменателе' and 'медиана по n': the table must reflect
    that the denominator is the total number of questions and the median is computed per n."""
    mod = _import_summarize()
    assert mod is not None, "summarize_scenarios module is missing"
    out = mod.build_table(str(run_dir / "run.json"))
    # the header or the rows must reference the denominator (все вопросы) and median by n
    assert "всего вопросов" in out.lower() or "questions" in out.lower() or "total" in out.lower() or "знаменатель" in out.lower(), \
        "the table must reflect that all questions are in the denominator"
    assert "медиана" in out.lower() or "median" in out.lower(), "the table must carry the median by n"
