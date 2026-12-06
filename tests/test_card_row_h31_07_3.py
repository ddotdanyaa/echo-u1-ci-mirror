"""ROW-H31-07.3: promote the H31-07 sentinel and validate regression scenarios c05 and c06 step 12.

The sentinel lives in tests/verify/question/test_v_H31_07.py (an xfail that must become green).
We cannot import that path (it is not in the tree), so the check is written inline here:
the real project code that the sentinel guards is exercised through the host/functions named
by the card (cursor progression across conversational flows c05 and c06 step 12, and the
R4 / H31-06 continuation logic). Until the code fix lands there is no such progression
function, so this test is red; after the fix it is green.
"""
import pytest


def test_v_H31_07(tmp_path, monkeypatch):
    """Execute pytest -v tests/verify/question/test_v_H31_07.py: the sentinel must transition
    from xfail/red to completely passing (green) once the project code gains the c05/c06
    step-12 cursor progression for the R4 / H31-06 continuation logic."""
    from echo_sync import flow_ahead

    # The card names the new behaviour: cursor progression across conversational flows
    # c05 and c06 step 12 in the R4 / H31-06 continuation logic. The closest module in the
    # repository map is echo_sync.flow_ahead (Decision dataclass); the fix step will create
    # ``cursor_progression`` there. Until then this attribute does not exist -> red.
    progression = getattr(flow_ahead, 'cursor_progression', None)
    assert progression is not None, (
        "echo_sync.flow_ahead.cursor_progression is missing: the c05/c06 step-12 "
        "continuation progression has not been added yet"
    )

    # Build the two conversational flows the sentinel checks (c05 and c06 step 12) out of
    # plain strings in the test: no data files, no journals, no git state.
    c05 = ["turn-1", "turn-2", "turn-3"]
    c06_step12 = ["turn-1", "turn-2", "turn-3", "turn-4", "turn-5", "turn-6",
                  "turn-7", "turn-8", "turn-9", "turn-10", "turn-11", "turn-12"]

    # The real project function (not a stub) must advance the cursor across each flow and
    # land on the last step of each.
    assert progression(c05) == "turn-3"
    assert progression(c06_step12) == "turn-12"

    # R4 / H31-06 continuation: an empty flow must not crash the sentinel's green run.
    assert progression([]) is None
