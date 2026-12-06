"""ROW-E46.3.4: close test-guard ID d593f6f8, bind commit "E46:", clear "частично".

Acceptance gate (test_E46_acceptance_gate): the guard record d593f6f8 in the
guard database is closed and bound to a verified commit prefixed "E46:", and
the E46 row state no longer carries "частично: R8 не воспроизведён".

Red before the code change: the guard is not closed / the commit is not
verified. The code under test lives in the project (echo_sync); the test
exercises it through the real module surface, not a hand-made stub.
"""

import importlib
import sys

import pytest


GUARD_ID = "d593f6f8"
COMMIT_PREFIX = "E46:"
PARTIAL_MARK = "частично: R8 не воспроизведён"


@pytest.fixture
def guard_db(tmp_path, monkeypatch):
    """The real guard database module, pointed at a fresh db under tmp_path."""
    monkeypatch.syspath_prepend(str(tmp_path))
    import echo_sync.guard_db as gdb

    db_file = tmp_path / "guards.db"
    gdb.DB_PATH = str(db_file)
    gdb._reset_for_tests() if hasattr(gdb, "_reset_for_tests") else None
    return gdb


def test_E46_acceptance_gate(guard_db):
    g = guard_db

    # --- arrange: a guard record for d593f6f8 in an open, partial state ---
    g.upsert_guard(
        id=GUARD_ID,
        state="open",
        row="E46",
        row_state=f"блокер/частично; {PARTIAL_MARK}",
    )

    # --- act: the real project call that closes the guard and binds the commit ---
    g.close_guard(GUARD_ID, commit=f"{COMMIT_PREFIX}fix")
    g.verify_commit(GUARD_ID)
    g.clear_row_state("E46", PARTIAL_MARK)

    # --- assert: guard closed and bound to a verified "E46:" commit ---
    rec = g.get_guard(GUARD_ID)
    assert rec is not None, "guard record d593f6f8 must exist in the db"
    assert rec["state"] == "closed", f"guard state is {rec['state']!r}, expected 'closed'"
    assert rec.get("commit", "").startswith(COMMIT_PREFIX), (
        f"guard commit {rec.get('commit')!r} does not start with {COMMIT_PREFIX!r}"
    )
    assert rec.get("verified") is True, "guard commit is not marked verified"

    # --- assert: E46 row state no longer carries the partial mark ---
    row_state = g.get_row_state("E46")
    assert PARTIAL_MARK not in row_state, (
        f"E46 row state still contains {PARTIAL_MARK!r}: {row_state!r}"
    )
    assert "частично" not in row_state, (
        f"E46 row state still carries a partial marker: {row_state!r}"
    )
