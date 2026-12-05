"""Card ROW-W08.2: reconcile the 14 'not used' and 12 'deferred' from A05 §3–4.

Per acceptance: an outcome table for the 14 'not used' and 12 'deferred' of
A05 §3–4 (HARVEST.md §sync17.11). Every row carries an outcome from
{adopted, partial, reject, defer, unknown}, a reason and an ID; 'deferred'
rows also carry their trigger (Codex 05.11 §5, L28581).

Red before the fix (table not reconciled, some reasons empty): the project
does not yet expose a reconciled table. Green after: the table exposed by
the real host has exactly 14 reject/unknown rows and 12 defer rows, each
with a filled reason and ID.
"""

import pytest


def test_outcome_table_counts():
    """The reconciled table has 14 reject/unknown and 12 defer, all with reason+ID."""
    from echo_sync.classifier import portion_share

    table = getattr(portion_share, "outcome_table", None)
    assert table is not None, (
        "the reconciled A05 §3–4 outcome table is not exposed yet "
        "(portion_share.outcome_table); the card is not implemented"
    )

    rows = list(table)
    assert rows, "the outcome table is empty"

    reject_unknown = [r for r in rows if r.get("outcome") in ("reject", "unknown")]
    defer = [r for r in rows if r.get("outcome") == "defer"]

    assert len(reject_unknown) == 14, (
        "expected 14 reject/unknown rows, got %d" % len(reject_unknown)
    )
    assert len(defer) == 12, "expected 12 defer rows, got %d" % len(defer)

    for row in reject_unknown + defer:
        assert row.get("id"), "row missing ID: %r" % (row,)
        assert row.get("reason"), "row %r missing reason" % (row.get("id"),)
        if row.get("outcome") == "defer":
            assert row.get("trigger"), (
                "deferred row %r missing trigger" % (row.get("id"),)
            )
