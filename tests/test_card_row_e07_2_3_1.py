"""ROW-E07.2.3.1: the input-paths map reads the decision (or refusal) with a reason.

The acceptance test lives in tests/test_ea_input_map.py by name only; the tree has no such file.
Everything the check needs is prepared here: a trace carrying a file and a line of
ANALYSIS_20261105/11_INPUT_PATHS_MAP.md with confirmed line numbers, a call to the real
project function ``read_input_paths`` with ``decision=None``, and the assertions that the
result mode is ``journal_only`` and the reason is not empty. Before the code fix the reason
is empty, so this test is red; after the fix it is green.
"""
import os
from pathlib import Path

import pytest


@pytest.fixture
def map_trace(tmp_path):
    """A trace with a file and a confirmed line of the input-paths map markdown."""
    analysis = tmp_path / "ANALYSIS_20261105"
    analysis.mkdir()
    map_file = analysis / "11_INPUT_PATHS_MAP.md"
    map_file.write_text("1: first path\n2: second path\n3: third path\n", encoding="utf-8")
    trace = tmp_path / "trace"
    trace.mkdir()
    (trace / "some_file.txt").write_text("payload", encoding="utf-8")
    return {
        "root": tmp_path,
        "trace_dir": trace,
        "map_file": map_file,
        "confirmed_lines": [1, 2, 3],
    }


def test_acceptance_map_reads_decision_or_refusal_with_reason(map_trace):
    from echo_sync import input_map

    result = input_map.read_input_paths(map_trace, decision=None)
    assert result.mode == "journal_only"
    assert result.reason != ""
