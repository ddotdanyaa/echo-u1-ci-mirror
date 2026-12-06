"""ROW-U218.1.4: verify harness reproducibility and lock the pinned SHA in the test record.

The pinned f5d5e9c7 SHA must produce a stable 'nothing fixed' self-build table across two
consecutive runs, and the SHA is recorded here and in the r5/I4.md baseline note so later
old-vs-new comparison (task 2) has a fixed reference.

The check runs the real project code (flag_compare self-build --table) twice and diffs the
output byte-for-byte; it asserts the r5/I4.md baseline line contains exactly one SHA
(f5d5e9c7) and the string 'nothing fixed'. It fails if any owner-wave marker leaks into the
harness output.
"""
import re
import subprocess
import sys
from pathlib import Path

import pytest

PINNED_SHA = "f5d5e9c7"
OWNER_WAVE_MARKERS = ("owner-wave", "owner_wave", "wave-marker", "wave_marker")


def _table_output():
    """Run the real project self-build table command once and return its stdout."""
    proc = subprocess.run(
        [sys.executable, "flag_compare.py", "--table"],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_harness_reproducible_and_pinned_sha_locked():
    first = _table_output()
    second = _table_output()
    assert first == second, "self-build --table output differs between consecutive runs"

    baseline = Path("r5/I4.md")
    assert baseline.exists(), "missing r5/I4.md baseline note"
    text = baseline.read_text(encoding="utf-8")
    shas = re.findall(r"[0-9a-f]{8}", text)
    assert shas == [PINNED_SHA], f"expected exactly one SHA {PINNED_SHA} in baseline, got {shas}"
    assert "nothing fixed" in text, "baseline note must state self-build reports zero fixes"

    for marker in OWNER_WAVE_MARKERS:
        assert marker not in first, f"owner-wave marker leaked into harness output: {marker}"
        assert marker not in text, f"owner-wave marker leaked into baseline note: {marker}"
