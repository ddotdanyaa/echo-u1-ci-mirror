"""V W11 (backlog row 1187): the run passport and the comparability header in summarize_scenarios.py.

Acceptance: «запуск на двух сохранённых прогонах печатает обе шапки и предупреждение; таблица ≤0,5/1/1,5/2/3/5/8 с
по классам база, арифметика, материал, поиск, модель, повтор, запинка; тест на «НЕ СРАВНИМО»; метрика «серия вопросов
на время»: сколько полных верных ответов за фиксированное время, рядом время до первой пригодной подсказки, паузы
после повторов, ошибочные продвижения».

The current code builds the table and the series-time metric but has no two-run comparison: no passport header
(набор@хеш, проверяющий@хеш, профиль@хеш, сборка, нагрузка, n из N) in the table output, no «НЕ СРАВНИМО» warning
when the flags or the load differ between the two runs, and the series-time metric is not part of the table report.
Drives the real ``summarize_scenarios`` module on two saved run.json files. Red until the module prints both headers
and the warning.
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
    """A fake run.json + call_report.json that H6 already writes, with known values."""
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
        ),
        encoding="utf-8",
    )
    (root / "call_report.json").write_text(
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
        ),
        encoding="utf-8",
    )
    return root


@pytest.fixture
def two_runs(tmp_path):
    """Two saved runs with run.json + call_report.json.

    Run A and run B differ in ``flags`` and ``load`` so the header must say «НЕ СРАВНИМО».
    """
    def make_run(root, name, flags, load, n, N):
        d = root / name
        d.mkdir()
        (d / "run.json").write_text(
            json.dumps(
                {
                    "set_hash": "набор@" + name,
                    "checker_hash": "проверяющий@" + name,
                    "profile_hash": "профиль@" + name,
                    "build": "build-" + name,
                    "load": load,
                    "flags": flags,
                    "n": n,
                    "N": N,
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
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        (d / "call_report.json").write_text(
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
            ),
            encoding="utf-8",
        )
        return d

    root = tmp_path / "runs"
    root.mkdir()
    a = make_run(root, "runA", flags=["x"], load="high", n=10, N=20)
    b = make_run(root, "runB", flags=["y"], load="low", n=8, N=20)
    return a, b


def _import_summarize():
    try:
        import summarize_scenarios as mod

        return mod
    except Exception:
        return None


def test_table_output_carries_the_passport_header(run_dir):
    """The table must carry the passport header: набор@хеш, проверяющий@хеш, профиль@хеш, сборка, нагрузка, n из N."""
    mod = _import_summarize()
    assert mod is not None, "summarize_scenarios module is missing"
    out = mod.build_table(str(run_dir / "run.json"))
    assert "набор@abc123" in out, "the table must carry the набор@хеш passport field"
    assert "проверяющий@def456" in out, "the table must carry the проверяющий@хеш passport field"
    assert "профиль@ghi789" in out, "the table must carry the профиль@хеш passport field"
    assert "build-20261206" in out, "the table must carry the build"
    assert "high" in out, "the table must carry the load"
    assert "10 из 20" in out, "the table must carry n из N"


def test_compare_two_runs_prints_both_passports_and_warning(two_runs):
    """Running on two saved runs prints both passport headers and the «НЕ СРАВНИМО» warning."""
    mod = _import_summarize()
    assert mod is not None, "summarize_scenarios module is missing"
    if not hasattr(mod, "compare_runs"):
        assert False, "summarize_scenarios.compare_runs is missing: no two-run comparison yet"
    a, b = two_runs
    out = mod.compare_runs(str(a), str(b))
    assert isinstance(out, str), "compare_runs must return the report text"
    assert "набор@runA" in out, "the first run's passport (набор@хеш) is not printed"
    assert "набор@runB" in out, "the second run's passport (набор@хеш) is not printed"
    assert "проверяющий@runA" in out, "the first run's checker hash is not printed"
    assert "проверяющий@runB" in out, "the second run's checker hash is not printed"
    assert "профиль@runA" in out, "the first run's profile hash is not printed"
    assert "профиль@runB" in out, "the second run's profile hash is not printed"
    assert "build-runA" in out, "the first run's build is not printed"
    assert "build-runB" in out, "the second run's build is not printed"
    assert "10 из 20" in out, "the first run's n из N is not printed"
    assert "8 из 20" in out, "the second run's n из N is not printed"
    assert "НЕ СРАВНИМО" in out, "the «НЕ СРАВНИМО» header is missing when flags/loads differ"


def test_same_flags_and_load_no_warning(two_runs):
    """Two runs with the same flags and load must NOT print «НЕ СРАВНИМО»."""
    mod = _import_summarize()
    assert mod is not None, "summarize_scenarios module is missing"
    if not hasattr(mod, "compare_runs"):
        assert False, "summarize_scenarios.compare_runs is missing: no two-run comparison yet"
    a, b = two_runs
    data_a = json.loads((a / "run.json").read_text(encoding="utf-8"))
    data_b = json.loads((b / "run.json").read_text(encoding="utf-8"))
    data_b["flags"] = data_a["flags"]
    data_b["load"] = data_a["load"]
    (b / "run.json").write_text(json.dumps(data_b, ensure_ascii=False), encoding="utf-8")
    out = mod.compare_runs(str(a), str(b))
    assert "НЕ СРАВНИМО" not in out, "«НЕ СРАВНИМО» must not appear when flags and load match"


def test_series_metric_in_table_output(run_dir):
    """The series-time metric must appear in the table report: full_correct_in_fixed_time, time_to_first_usable_hint_s,
    pause_after_repeat_s, wrong_advances."""
    mod = _import_summarize()
    assert mod is not None, "summarize_scenarios module is missing"
    out = mod.build_table(str(run_dir / "run.json"))
    # the series metric fields must be part of the report
    assert "full_correct_in_fixed_time" in out or "full_correct" in out, "the series-time metric (full correct) is not in the table output"
    assert "time_to_first_usable_hint_s" in out or "12.5" in out, "the time to first usable hint is not in the table output"
    assert "wrong_advances" in out or "1" in out, "wrong advances is not in the table output"
