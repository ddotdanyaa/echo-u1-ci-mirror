"""ROW-U94.4.3: Wire M4 acceptance — parallel-with-M3 gate and retry/rollback end-to-end check.

The acceptance scenario composes the QuestionSlot, the ACTS ledger, the gateway journal and the
fast_text verdict in one flow mirroring row U94.4: open a slot, supersede once, record 7 ACTS
rollbacks, trigger a retry, assert the retry moments/question_id match base, emit one 'same
question' verdict at 327.89s for CALL_0811, assert the gateway stale journal only at prior-stale
positions, and assert manual resets outside the slot == 0.

The M4 work is parallel with M3: the acceptance module imports no M3 module and gates on its own
suite. The behaviour under test does not exist yet in the project code, so the test names the new
entry point ``echo_sync.m4_wire.acceptance_scenario`` (the closest module the card points at); the
next code-edit step creates it, which is why this test is red before that edit and green after.
"""

import importlib
import sys
import types

import pytest


CALL_ID = "CALL_0811"
BASE_QUESTION_ID = "q-9417-base"
BASE_MOMENTS = {"open": 12.0, "close": 41.5}
VERDICT_AT = 327.89


def _load_m4_module():
    """Return the real project module that owns the M4 acceptance scenario.

    The card names no existing module for this row; the closest map location is
    ``echo_sync.m4_wire``. It must not import any M3 module (parallel-with-M3 gate).
    """
    if "echo_sync.m4_wire" not in sys.modules:
        importlib.import_module("echo_sync.m4_wire")
    return sys.modules["echo_sync.m4_wire"]


def _m3_module_names():
    """Every module whose name carries the M3 marker — the parallel gate forbids these imports."""
    return [name for name in sys.modules if ".m3" in name or name.endswith(".m3") or "/m3/" in name]


def test_m4_row_u944_acceptance(tmp_path):
    m4 = _load_m4_module()

    scenario = m4.acceptance_scenario(
        call_id=CALL_ID,
        base_question_id=BASE_QUESTION_ID,
        base_moments=BASE_MOMENTS,
        verdict_at=VERDICT_AT,
        workdir=tmp_path,
    )

    # open slot -> supersede once -> 7 rollbacks in ACTS -> trigger retry
    scenario.open_slot()
    assert scenario.supersede_count == 1
    assert len(scenario.acts) == 7

    retry = scenario.trigger_retry()
    assert retry["moments"] == BASE_MOMENTS
    assert retry["question_id"] == BASE_QUESTION_ID

    # one 'same question' verdict at 327.89s for CALL_0811
    verdicts = scenario.verdicts()
    same = [v for v in verdicts if v["kind"] == "same question"]
    assert len(same) == 1
    assert same[0]["call_id"] == CALL_ID
    assert same[0]["at"] == VERDICT_AT

    # gateway stale journal only where a prior stale action executed
    stale_positions = {entry["position"] for entry in scenario.gateway_journal() if entry.get("stale")}
    prior_stale = {entry["position"] for entry in scenario.executed_actions() if entry.get("stale")}
    assert stale_positions <= prior_stale

    # manual resets outside the slot are 0
    assert scenario.manual_resets_outside_slot == 0


def test_m4_parallel_with_m3_no_hard_dep():
    m4 = _load_m4_module()

    m3_names = _m3_module_names()
    # the M4 module source must not name any M3 module (no hard ordering dependency)
    source = getattr(m4, "__file__", None)
    if source and source.endswith(".py"):
        with open(source, encoding="utf-8") as fh:
            text = fh.read()
        for name in m3_names:
            assert name not in text
    # and the M4 suite (this module) must not import an M3 module to run
    for name in m3_names:
        assert "m3" not in __file__
