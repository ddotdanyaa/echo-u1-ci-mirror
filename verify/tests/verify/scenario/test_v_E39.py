"""V E39 (backlog row 1128): the A07 §6 «пригодно X из N» column in the comparison table.

Acceptance (one behaviour, narrowed from the row): the table built from a saved run must carry,
for every class row, the contract column «пригодно X из N» — the number of suitable answers out
of the total questions in the denominator. Nothing here checks the passport header (that is W11),
the «0 вопросов» label, the ACK columns or «DEVICE NOT TESTED»: those are separate behaviours.
The row says the contract columns are NOT in the table yet, so this is red until an editable
module (tools/, echo_sync/) supplies them.

The test drives the REAL table builder on a saved run.json (the same input H6 already writes),
never the source text: it reads the produced table and requires «пригодно X из N» in every row.
It prefers the editable home of the module (tools.summarize_scenarios) and falls back to the root
module that exists today, so the green fix can live in tools/ without touching the root.
"""
import json
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parents[2]
for _path in (str(_REPO), str(_REPO / "tests")):
    if _path not in sys.path:
        sys.path.insert(0, _path)

CLASS_ORDER = ["база", "арифметика", "материал", "поиск", "модель", "повтор", "запинка"]


def _import_table_builder():
    """The real table builder. Prefer the editable tools/ home; fall back to today's root module."""
    for name in ("tools.summarize_scenarios", "summarize_scenarios"):
        try:
            return __import__(name, fromlist=["build_table"])
        except Exception:
            continue
    return None


def _run_json(tmp_path, classes=None):
    """A fake run.json that H6 already writes, with the per-class contract counts filled in."""
    root = tmp_path / "run"
    root.mkdir()
    if classes is None:
        classes = {
            "база": {"p50": 0.4, "p95": 0.5, "discarded_pcm_s": 1.2, "jobs_cancelled": 0,
                     "suitable": 8, "total": 10},
            "арифметика": {"p50": 0.6, "p95": 0.9, "discarded_pcm_s": 0.0, "jobs_cancelled": 1,
                           "suitable": 7, "total": 10},
            "материал": {"p50": 0.8, "p95": 1.4, "discarded_pcm_s": 2.5, "jobs_cancelled": 0,
                         "suitable": 9, "total": 10},
            "поиск": {"p50": 1.0, "p95": 1.9, "discarded_pcm_s": 0.3, "jobs_cancelled": 2,
                      "suitable": 6, "total": 10},
            "модель": {"p50": 1.2, "p95": 2.9, "discarded_pcm_s": 0.0, "jobs_cancelled": 0,
                       "suitable": 5, "total": 10},
            "повтор": {"p50": 1.5, "p95": 4.9, "discarded_pcm_s": 4.1, "jobs_cancelled": 1,
                       "suitable": 8, "total": 10},
            "запинка": {"p50": 2.0, "p95": 7.9, "discarded_pcm_s": 0.0, "jobs_cancelled": 0,
                        "suitable": 4, "total": 5},
        }
    root.joinpath("run.json").write_text(
        json.dumps({"hours": 2.0, "error_count": 0, "classes": classes}, ensure_ascii=False),
        encoding="utf-8",
    )
    return root


def test_table_rows_carry_suitable_x_of_n(tmp_path):
    """One E39 behaviour: every class row of the comparison table must carry the contract column
    «пригодно X из N» (suitable answers out of the total questions in the denominator), and the
    numbers must be the ones the run recorded. Red: the table that is built today prints only
    class/p50/p95/discarded_pcm_s/jobs_cancelled."""
    mod = _import_table_builder()
    assert mod is not None and hasattr(mod, "build_table"), (
        "the table builder (summarize_scenarios, tools/ or root) is missing"
    )
    run_dir = _run_json(tmp_path)
    out = mod.build_table(str(run_dir / "run.json"))
    assert isinstance(out, str) and out.strip(), "the table builder must return the report text"
    for cls in CLASS_ORDER:
        assert cls in out, f"the table must contain the class row {cls!r}"
    # the «база» row must echo the recorded counts: пригодни 8 из 10 (all questions in denominator)
    base_line = next((l for l in out.splitlines() if l.startswith("база\t")), "")
    assert base_line, "the table must have a «база» row"
    assert "пригодно" in base_line and "из" in base_line, (
        f"the «база» row must carry «пригодно X из N»: {base_line!r}"
    )
    assert "8 из 10" in base_line, (
        f"the «база» row must echo the recorded suitable/total (8 из 10): {base_line!r}"
    )
    # every class row must carry the column, not just «база»
    for line in out.splitlines():
        if line.split("\t")[0] in CLASS_ORDER:
            assert "пригодно" in line and "из" in line, (
                f"each class row must carry «пригодно X из N»: {line!r}"
            )
