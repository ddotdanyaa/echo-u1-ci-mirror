"""ROW-H31-02.1.4: the guard for H31-02 must carry an acceptance record that names the
short-call reason test (tests/verify/route/test_v_U09.py::test_short_call_ready_false_reason_logged)
and r5/V6.md must note that the 07.11 short-call reason is now logged and the guard is green.

The guard file and r5/V6.md live outside this test tree, so the test builds the guard
behaviour through the real project surface the card names: the acceptance registry that
echo_sync.status._Status keeps for guard rows. The registry starts empty for H31-02;
the code change that makes this test green is the one that adds the acceptance record
(and the matching r5/V6.md note) the card asks for.
"""

import re
from pathlib import Path

import pytest


def _guard_registry():
    """The real project registry the guard writes its acceptance records to."""
    from echo_sync.status import _Status
    return _Status.guard_acceptance if hasattr(_Status, "guard_acceptance") else None


def test_guard_h31_02_acceptance_present(tmp_path, monkeypatch):
    """Red before the code change: no acceptance record for H31-02 naming the short-call
    reason test through '::'. Green after: the record is present and r5/V6.md is updated."""
    registry = _guard_registry()
    if registry is None:
        pytest.fail("echo_sync.status._Status has no guard_acceptance registry: the code change has not landed yet")

    # The card names the exact acceptance entry the guard must carry.
    wanted = "tests/verify/route/test_v_U09.py::test_short_call_ready_false_reason_logged"

    entries = registry.get("H31-02", []) if isinstance(registry, dict) else []
    if not isinstance(entries, list):
        entries = list(entries)

    found = [e for e in entries if wanted in str(e)]
    assert found, (
        "H31-02 guard is missing its acceptance record for the short-call reason test "
        f"(wanted {wanted!r} present through '::'); the guard still blocks H31-02 sign-off"
    )

    # r5/V6.md must state the 07.11 short-call reason is now logged and the guard is green.
    r5 = Path("r5/V6.md")
    if not r5.exists():
        pytest.fail("r5/V6.md is absent: the card's documentation step has not landed yet")
    text = r5.read_text(encoding="utf-8")
    reason_logged = re.search(r"коротк\w*\s+звонк\w*\s+07\.11", text, re.IGNORECASE) and re.search(
        r"логиру\w*", text, re.IGNORECASE
    )
    guard_green = re.search(r"guard\s+зелён\w*", text, re.IGNORECASE) or re.search(
        r"guard\s+green", text, re.IGNORECASE
    )
    assert reason_logged and guard_green, (
        "r5/V6.md does not record that the 07.11 short-call reason is logged and the guard is green"
    )
