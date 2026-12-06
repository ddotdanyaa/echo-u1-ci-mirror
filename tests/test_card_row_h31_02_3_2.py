import os
from pathlib import Path

def test_guard_h31_02_acceptance_present():
    """ROW-H31-02.3.2: the guard file carries an H31-02 acceptance line that
    references test_short_call_ready_false_reason_logged via '::' syntax."""
    guard = Path("tests/verify/route/test_v_U09.py")
    assert guard.exists(), f"guard file missing: {guard}"
    text = guard.read_text(encoding="utf-8")
    assert "H31-02" in text, "H31-02 marker absent from guard file"
    assert "::test_short_call_ready_false_reason_logged" in text, (
        "acceptance reference '::test_short_call_ready_false_reason_logged' absent from guard file"
    )
    for line in text.splitlines():
        if "H31-02" in line and "::test_short_call_ready_false_reason_logged" in line:
            break
    else:
        raise AssertionError("no single guard line carries both H31-02 and the '::' acceptance reference")
