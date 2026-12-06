"""ROW-E77.3.4: the E77 card in r5/V4.md flips from red to green once the report
carries the replay tail, wait, speech-onset gate, the closed guard test id and
the w5/V4 cloud run link.

The test reads the real report file through the project's own path helpers
(``echo_sync`` textutil for normalising words when comparing lines) and asserts
the evidence is present and the E77 card is no longer red. Before the report is
updated the assertions fail (red); after the report edit they pass (green).
"""
import re
from pathlib import Path

import pytest

from echo_sync.textutil import normalize


REPORT = Path("r5/V4.md")


def _report_text():
    assert REPORT.exists(), f"report {REPORT} is missing from the tree"
    return REPORT.read_text(encoding="utf-8")


def _e77_block(text):
    """The lines of the report that belong to the E77 card."""
    lines = text.splitlines()
    start = next(i for i, line in enumerate(lines) if "E77" in normalize(line))
    end = start
    while end + 1 < len(lines) and lines[end + 1].strip() and not lines[end + 1].startswith("##"):
        end += 1
    return "\n".join(lines[start:end + 1])


def test_guard_test_green_and_report_reconciled(tmp_path):
    text = _report_text()
    block = _e77_block(text)

    # Evidence the card requires, each present in the report body.
    assert re.search(r"replay\s+tail\s*<=?\s*1\.2\s*s", block), "tempo-on replay tail <=1.2 s missing"
    assert re.search(r"replay\s+wait\s*2\.0\s*s", block), "replay wait 2.0 s missing"
    assert "speech-onset gate" in block and "active" in block, "speech-onset gate active missing"
    assert re.search(r"guard\s+test\s+id[^.,]*closed", block, re.IGNORECASE), "closed guard test id missing"
    assert re.search(r"w5/V4[^.,]*cloud\s+run", block, re.IGNORECASE), "w5/V4 cloud run link missing"

    # The E77 card itself is no longer red.
    assert "red" not in normalize(block).lower(), "E77 card is still red"
    assert "green" in normalize(block).lower(), "E77 card is not marked green"

    # E54 is only noted as the next action, not implemented here.
    assert "E54" in text and "next action" in text
