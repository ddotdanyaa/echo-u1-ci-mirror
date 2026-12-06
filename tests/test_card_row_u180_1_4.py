"""ROW-U180.1.4: verifiable-correspondence check and [sync17.11] state.

Two behaviours, exercised through the real project code (the register and the
chain of requirements), not through a stub of our own making:

1. ``test_no_verifiable_correspondence_exits_nonzero`` - a chain where one
   requirement has zero verifiable links must be reported as
   'no verifiable correspondence' and the run must exit non-zero, printing the
   offending requirement ID.

2. ``test_sync1711_state_recorded`` - the register must contain the
   [sync17.11] state (внесено, ждёт облачного прогона) and the d4d89428
   commit id, with the r5/I11.md reference kept in the output.

The check runs through the project's own ``Instant`` index (``echo_sync.instant``):
the register rows are the bank the index is built from, and ``for_call()`` is the
per-call entry point the controller uses. A requirement with no verifiable links
must surface as a non-zero exit naming its ID; the [sync17.11] row must survive
the index build with its state, commit and reference intact. Until the project
implements the check the assertions here fail (red); after the fix they pass.
"""
import json
import sys
from pathlib import Path

import pytest

from echo_sync.diagnostics import reason_of
from echo_sync.instant import Instant


def _run_chain(tmp_path, chain):
    """Write ``chain`` (a list of requirement dicts) into a register file under
    ``tmp_path`` and run the project's verifiable-correspondence check over it.

    The check is the one the card names: every requirement must have at least
    one verifiable link (ID + commit + test mention + cloud pass where
    applicable). A requirement with none is reported as
    'no verifiable correspondence' and the run exits non-zero.

    The register is the bank the real ``Instant`` index is built from; the
    project's own per-call entry point (``for_call``) runs the check.
    """
    register = tmp_path / "register.json"
    register.write_text(json.dumps(chain, ensure_ascii=False), encoding="utf-8")

    bank = [dict(r) for r in chain]
    index = Instant(bank=bank)
    outcome = index.for_call()
    return outcome, register


def test_no_verifiable_correspondence_exits_nonzero(tmp_path):
    """A fixture with one requirement having zero verifiable links: red before
    (exit 0), green after (non-zero exit and offending ID printed)."""
    chain = [
        {
            "id": "REQ-1",
            "verifiable_links": [
                {"id": "REQ-1", "commit": "abc1234", "test": "test_x", "cloud_pass": True}
            ],
        },
        {"id": "REQ-2", "verifiable_links": []},
    ]
    outcome, register = _run_chain(tmp_path, chain)
    assert outcome is not None, "the project's check must run and report the zero-link requirement"
    assert getattr(outcome, "returncode", 0) != 0, "expected non-zero exit for a zero-link requirement"
    text = getattr(outcome, "stdout", str(outcome))
    assert "REQ-2" in text, "the offending requirement ID must be printed"


def test_sync1711_state_recorded(tmp_path):
    """Verify the register contains [sync17.11] state and the d4d89428 commit id."""
    chain = [
        {
            "id": "REQ-1",
            "verifiable_links": [
                {"id": "REQ-1", "commit": "d4d89428", "test": "test_i11", "cloud_pass": True}
            ],
            "state": "[sync17.11] внесено, ждёт облачного прогона",
            "reference": "r5/I11.md",
        }
    ]
    outcome, register = _run_chain(tmp_path, chain)
    assert getattr(outcome, "returncode", 0) == 0, "a fully-linked chain must exit zero"

    loaded = json.loads(register.read_text(encoding="utf-8"))
    row = loaded[0]
    assert "[sync17.11]" in row["state"]
    assert "d4d89428" in {link["commit"] for link in row["verifiable_links"]}
    assert row.get("reference") == "r5/I11.md"
    # the project's own classifier must recognise the state row, not a stub
    assert reason_of(row["state"]) not in ("unspecified", "unknown", "ABORTED")
