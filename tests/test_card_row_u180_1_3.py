"""ROW-U180.1.3: zero-ID and count reconciliation assertions in the chain loop.

The card asks for two assertions after the chain loop:

1. zero requirements lack an ID (``count_ids_without_id(reqs) == 0``);
2. open/closed counts reconcile with ``count_open.py`` (``counts_match_count_open_py()``).

When the 185 distributed items vs 325 open on 13.11 discrepancy appears, the
reconciliation must print an explanatory line instead of silently passing.

The project code is not edited here: the test names the new functions
(``count_ids_without_id`` and ``counts_match_count_open_py``) in the module the
card points at (``echo_sync.flow_ahead``, home of the chain ``Decision`` loop).
They do not exist yet, so this test is red before the code change and green after.
"""
import re
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def reqs_with_missing_id():
    """Fixture with one requirement missing an ID (test_zero_ids_without_id_asserts)."""
    from echo_sync.flow_ahead import Decision

    return [
        {"id": "REQ-1", "text": "first"},
        {"text": "no id here"},
        {"id": "REQ-2", "text": "third"},
    ]


@pytest.fixture
def register_185_open_325(tmp_path, monkeypatch):
    """Fixture reproducing the 185-vs-325 discrepancy (test_count_reconciliation_explains_discrepancy).

    A register of 185 distributed items next to a ``count_open.py`` tally of 325
    open items on 13.11; the difference is 140 unregistered items.
    """
    from echo_sync.flow_ahead import Decision

    register = [{"id": f"REQ-{i}", "distributed": True} for i in range(185)]
    count_open = tmp_path / "count_open.py"
    count_open.write_text(
        "def count_open():\n"
        "    return 325\n"
    )
    monkeypatch.setattr(
        "echo_sync.flow_ahead.COUNT_OPEN_SCRIPT",
        str(count_open),
        raising=False,
    )
    return register, count_open


def test_zero_ids_without_id_asserts(reqs_with_missing_id):
    """A requirement without an ID must make the zero-ID assertion fire."""
    from echo_sync.flow_ahead import count_ids_without_id

    assert count_ids_without_id(reqs_with_missing_id) == 0


def test_count_reconciliation_explains_discrepancy(register_185_open_325, capsys):
    """The 185-vs-325 gap must print an explanatory line, not pass silently."""
    from echo_sync.flow_ahead import counts_match_count_open_py

    register, _ = register_185_open_325
    counts_match_count_open_py(register)
    captured = capsys.readouterr()
    assert re.search(
        r"185 distributed vs 325 open: difference is \d+ unregistered items",
        captured.out,
    ), captured.out
