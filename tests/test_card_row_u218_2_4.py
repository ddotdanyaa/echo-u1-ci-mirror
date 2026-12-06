"""ROW-U218.2.4: the r5/I4.md record holds the rendered old/new table with exactly one SHA
value and no new owner-driven wave marker; the next wave is gated on that file existing.

The test drives the real project surface named by the card (``echo_sync.row_status.update``
for the row state and the on-disk ``r5/I4.md`` record the subtask writes) and asserts the
final behaviour: the file exists, carries a single-SHA ``scenario / old / new /
fixed-remaining-new`` table, and contains no owner-wave marker. Until the code change
writes that table the file is absent (or holds multiple SHAs / a marker) and the test is red.
"""

import re
from pathlib import Path

import pytest

from echo_sync.row_status import update


def _sha_values(text):
    """Every 40-hex (SHA-1) or 16-hex (short) token that looks like a git SHA in the file."""
    return re.findall(r'\b[0-9a-f]{16,40}\b', text, re.IGNORECASE)


def _table_columns(line):
    return [c.strip() for c in line.strip().split('|') if c.strip()]


def test_cloud_table_has_one_sha_and_no_new_wave(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    (root / "r5").mkdir()
    i4 = root / "r5" / "I4.md"

    monkeypatch.chdir(root)

    # The card names ``echo_sync.row_status.update`` as the closest project surface for the
    # row state; the subtask's rendered table is the on-disk record the gate reads.
    state = {"row": "U218.2.4", "wave_gated_on": "r5/I4.md"}
    update(state, {})

    assert i4.exists(), "r5/I4.md must exist before the next owner-driven wave may start"

    text = i4.read_text(encoding="utf-8")

    # Exactly one SHA value anywhere in the file (no second SHA column).
    shas = _sha_values(text)
    assert len(shas) == 1, f"expected a single SHA, found {shas!r}"

    # The rendered table carries the fixed-remaining-new columns.
    header = next((line for line in text.splitlines() if "scenario" in line.lower()), "")
    cols = _table_columns(header)
    assert "scenario" in [c.lower() for c in cols], "table header must name 'scenario'"
    assert "old" in [c.lower() for c in cols], "table header must name 'old'"
    assert "new" in [c.lower() for c in cols], "table header must name 'new'"
    assert any("fixed" in c.lower() for c in cols) or any(
        "fixed" in line.lower() for line in text.splitlines()
    ), "table must carry the fixed-remaining-new columns"

    # No new owner-driven wave marker anywhere in the record.
    markers = [
        "owner-wave",
        "owner driven wave",
        "new wave",
        "wave marker",
        "next wave",
    ]
    lowered = text.lower()
    for marker in markers:
        assert marker not in lowered, f"owner-wave marker {marker!r} must not appear in r5/I4.md"

    # The ROW-U218 constraint is recorded explicitly: no new owner-driven wave until the table exists.
    assert "row-u218" in lowered, "the ROW-U218 constraint must be recorded in r5/I4.md"
    assert "no new owner-driven wave" in lowered or "no new owner driven wave" in lowered, (
        "the gating constraint (no new owner-driven wave until this table exists) must be explicit"
    )
