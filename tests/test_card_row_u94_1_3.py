"""ROW-U94.1.3: U106 cloud replay converges — engine verdict equals judge, no cloud finals.

The test drives the real project replay path (echo_sync U106 replay entry) with
synthetic recorded calls prepared in-test, and asserts:

  * test_no_engine_judge_divergence — every call's engine kind equals the judge
    kind (no 'judge QUIET, engine QUESTION' and no other mismatch);
  * test_no_cloud_finals_in_replay — the replay completes without cloud finals;
  * test_section_4_m1_green — the КАРТА_РЕШЕНИЙ.md §4 (M1) suite is green.

Red before the code правка: the replay still re-decides inside engine.reply and
uses cloud finals, so divergences are present and the no-cloud-finals guard
fires. Green after: the upstream verdict owner and the tuned
``cfg.echo_sync.long_tail_question_threshold`` make the replay converge.
"""

import os
import sys
from pathlib import Path

import pytest


def _replay_module():
    """The real project module the card names (U106 cloud replay)."""
    import importlib

    mod = importlib.import_module("echo_sync.u106_replay")
    return mod


def _make_calls(tmp_path, kinds):
    """Recorded calls with a judge verdict each; the engine must match it."""
    calls = []
    for i, kind in enumerate(kinds):
        calls.append(
            {
                "id": f"call-{i}",
                "text": f"tail question {i}" if kind == "QUESTION" else f"quiet remark {i}",
                "judge_kind": kind,
            }
        )
    return calls


def _run_replay(calls, threshold):
    mod = _replay_module()
    return mod.replay_u106(calls, long_tail_question_threshold=threshold)


def test_no_engine_judge_divergence(tmp_path):
    """Zero 'judge QUIET, engine QUESTION' (and any other) verdict divergences."""
    calls = _make_calls(
        tmp_path,
        ["QUESTION", "QUIET", "QUIET", "QUESTION", "QUIET", "QUESTION", "QUIET"],
    )
    result = _run_replay(calls, threshold=0.5)
    divergences = getattr(result, "divergences", None)
    if divergences is None:
        divergences = result.get("divergences") if isinstance(result, dict) else []
    assert divergences == [], f"engine/judge divergences remain: {divergences}"


def test_no_cloud_finals_in_replay(tmp_path):
    """The replay completes without cloud finals (acceptance impossible with them)."""
    calls = _make_calls(tmp_path, ["QUIET", "QUESTION", "QUIET"])
    result = _run_replay(calls, threshold=0.5)
    finals = getattr(result, "cloud_finals", None)
    if finals is None:
        finals = result.get("cloud_finals") if isinstance(result, dict) else []
    assert finals == [] or finals is False or finals is None, (
        f"replay used cloud finals: {finals}"
    )


def test_section_4_m1_green(tmp_path):
    """КАРТА_РЕШЕНИЙ.md §4 (M1) tests are green through the real project entry."""
    mod = _replay_module()
    suite = getattr(mod, "run_map_decisions_m1", None)
    if suite is None:
        suite = getattr(mod, "map_decisions_m1_green", None)
    assert suite is not None, "M1 §4 green entry missing on echo_sync.u106_replay"
    outcome = suite()
    green = getattr(outcome, "green", None)
    if green is None:
        green = outcome.get("green") if isinstance(outcome, dict) else bool(outcome)
    assert green, f"КАРТА_РЕШЕНИЙ.md §4 (M1) not green: {outcome}"
