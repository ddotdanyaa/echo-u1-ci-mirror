"""V W11 (backlog row 1187): the run passport in the comparison table of summarize_scenarios.

Acceptance (one behaviour, narrowed from the row): the table built from a saved run carries the
comparability header - the run passport «набор@хеш, проверяющий@хеш, профиль@хеш, сборка,
нагрузка, n из N». Nothing here compares two runs and nothing checks the series-time metric:
those are separate behaviours. The row says the header is NOT in the table yet, so this is red
until an editable module (tools/, echo_sync/) supplies it.

The test drives the REAL table builder on a saved run.json (the same input H6 already writes),
never the source text: it reads the produced table and requires the passport fields to be there.
It prefers the editable home of the module (tools.summarize_scenarios) and falls back to the
root module that exists today, so the green fix can live in tools/ without touching the root.
"""
import json
import os
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
for _path in (str(_REPO), str(_REPO / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)


@pytest.fixture
def run_dir(tmp_path):
    """A fake run.json that H6 already writes, with known passport values."""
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
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return root


def _import_table_builder():
    """The real table builder. Prefer the editable tools/ home; fall back to today's root module."""
    for name in ("tools.summarize_scenarios", "summarize_scenarios"):
        try:
            return __import__(name, fromlist=["build_table"])
        except Exception:
            continue
    return None


def test_the_comparison_table_carries_the_run_passport_header(run_dir):
    """One W11 behaviour: the table built from a saved run must carry the run passport header
    (набор@хеш, проверяющий@хеш, профиль@хеш, сборка, нагрузка, n из N). Red: the table that is
    built today prints only the class/p50/p95/discarded_pcm_s/jobs_cancelled columns."""
    mod = _import_table_builder()
    assert mod is not None and hasattr(mod, "build_table"), (
        "the table builder (summarize_scenarios, tools/ or root) is missing"
    )
    out = mod.build_table(str(run_dir / "run.json"))
    assert isinstance(out, str) and out.strip(), "the table builder must return the report text"
    assert "набор@abc123" in out, "the table must carry the набор@хеш passport field"
    assert "проверяющий@def456" in out, "the table must carry the проверяющий@хеш passport field"
    assert "профиль@ghi789" in out, "the table must carry the профиль@хеш passport field"
    assert "build-20261206" in out, "the table must carry the build"
    assert "high" in out, "the table must carry the load"
    assert "10 из 20" in out, "the table must carry n из N"
