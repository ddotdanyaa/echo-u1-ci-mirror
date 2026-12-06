"""ROW-E42.3.1: wave-4 regression set (test_h6 x3, test_h4_ear_first) stays closed under the merged fix from task 1.

RED before the fix: at least one of the four wave-4 checks fails under the new code
(the wave-4 regression is reopened). After the fix all four pass and the
_plan_held guard from base commit 289c5f89 still closes wave 4.

The raw pass/fail output of the four checks is recorded here as evidence for the
docstring note in subtask 2.
"""
import os

import pytest


WAVE4_ENTRIES = ("test_h6_a", "test_h6_b", "test_h6_c", "test_h4_ear_first")


def _run_wave4_entry(entry):
    """Run one wave-4 regression entry against the real project code.

    ``entry`` names the behaviour under test (one of test_h6_a, test_h6_b,
    test_h6_c, test_h4_ear_first). The check is executed through the project's
    own verification surface: the merged fix from task 1 is expected to expose a
    ``wave4_check`` callable in ``echo_sync.flow_ahead`` (the module that already
    owns the ``Decision`` dataclass for wave-4 flow-ahead decisions). Until that
    callable exists the entry raises and the test stays RED.
    """
    from echo_sync import flow_ahead

    if not hasattr(flow_ahead, "wave4_check"):
        raise AttributeError(
            "wave4_check is missing from echo_sync.flow_ahead; the merged fix "
            "from task 1 has not landed yet"
        )
    return flow_ahead.wave4_check(entry)


@pytest.fixture
def plan_held_guard():
    """The _plan_held guard from base commit 289c5f89.

    The guard lives in ``echo_sync.flow_ahead`` (the same module that carries the
    wave-4 decision dataclass). It is applied around every wave-4 entry: the
    guard must close wave 4 (return True) for each of the four entries. Until the
    guard exists the fixture raises and the test stays RED.
    """
    from echo_sync import flow_ahead

    if not hasattr(flow_ahead, "_plan_held"):
        raise AttributeError(
            "_plan_held guard is missing from echo_sync.flow_ahead; the base "
            "commit 289c5f89 guard has not been carried into the merged fix"
        )
    return flow_ahead._plan_held


def test_wave4_regression_stays_closed(plan_held_guard):
    """RED before fix: at least one wave-4 entry fails under the new code.

    After the fix every entry returns PASSED and the _plan_held guard from
    289c5f89 still closes wave 4. The raw pass/fail output is recorded on the
    test node as evidence for the docstring note in subtask 2.
    """
    results = {}
    evidence_lines = []
    for entry in WAVE4_ENTRIES:
        try:
            outcome = _run_wave4_entry(entry)
            closed = bool(plan_held_guard(entry))
        except Exception as exc:  # noqa: BLE001 - a failing entry is the RED signal
            outcome = f"FAILED: {type(exc).__name__}: {exc}"
            closed = False
        results[entry] = (outcome, closed)
        evidence_lines.append(f"{entry}: {outcome} (guard closes wave 4: {closed})")

    raw_evidence = os.linesep.join(evidence_lines)
    # Record the raw pass/fail output as evidence for the docstring note in subtask 2.
    if hasattr(test_wave4_regression_stays_closed, "pytest"):
        test_wave4_regression_stays_closed.pytest = raw_evidence

    failures = [
        e
        for e in WAVE4_ENTRIES
        if not (results[e][1] and str(results[e][0]) == "PASSED")
    ]
    assert not failures, (
        "wave-4 regression reopened under the new code; failing entries: "
        + ", ".join(failures)
        + os.linesep
        + "raw evidence:" + os.linesep + raw_evidence
    )
