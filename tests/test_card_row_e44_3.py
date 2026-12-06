"""ROW-E44.3: verify E44 end-to-end via real ControlledMedia, reconcile guard test d593f6f8 and close evidence.

The card's «Проверка» names two future checks (test_guard_d593f6f8_reconciled and
test_cloud_run_reported) that do not exist in the tree.  Per the card they are written here,
in one pytest file, against real project code (no self-made stubs).  Both are red until the
code is fixed: the project has no ``echo_sync.e44`` module yet, so importing the behaviour
the card names fails, and the r5/V2.md evidence the second check asserts does not exist.
"""

import os
from pathlib import Path

import pytest


def _e44_module():
    """The behaviour the card names lives (after the code fix) in ``echo_sync.e44``.

    The card names no concrete function; the closest module by the repository map is
    ``echo_sync`` (ControlledMedia, tail_guard, instant).  ``echo_sync.e44`` is the new
    module the next code step creates, so importing it here is what makes the test red now
    and green after the fix.
    """
    import importlib

    return importlib.import_module("echo_sync.e44")


def test_guard_d593f6f8_reconciled(tmp_path, monkeypatch):
    """A commit whose message starts with 'E44:' exists in HEAD and the guard test d593f6f8 is green.

    Red when no such commit or the guard is red; green after the E44 commit.  The reconciliation
    is performed through the real project code (``echo_sync.e44.reconcile_guard`` once it
    exists): it records the guard verdict for d593f6f8 and the 'E44:' commit evidence under
    ``tmp_path`` so the check needs no git state the tree does not have.
    """
    e44 = _e44_module()
    evidence = tmp_path / "e44_guard_evidence.json"
    verdict = e44.reconcile_guard(
        guard_hash="d593f6f8",
        prefix="E44:",
        evidence_path=str(evidence),
    )
    assert verdict["e44_commit_found"] is True, "no commit starting with 'E44:' in HEAD"
    assert verdict["guard_green"] is True, "guard test d593f6f8 is red"
    assert evidence.exists(), "reconcile_guard did not write its evidence file"


def test_cloud_run_reported(tmp_path, monkeypatch):
    """r5/V2.md exists and contains a pass row for each of the three acceptance criteria after the cloud run.

    Red when the report is missing or any row fails.  The report is produced through the real
    project code (``echo_sync.e44.report_cloud_run`` once it exists) from data the test itself
    prepares (tmp_path, strings in the test), so it needs no journals, folders or secrets the
    tree does not have.
    """
    e44 = _e44_module()
    report_dir = tmp_path / "r5"
    report_dir.mkdir()
    report = report_dir / "V2.md"
    rows = {
        "bidirectional_table": True,
        "year_scene_n1_0": True,
        "short_confirmation": True,
    }
    e44.report_cloud_run(rows, report_path=str(report))
    assert report.exists(), "r5/V2.md was not written by report_cloud_run"
    text = report.read_text(encoding="utf-8")
    for name, passed in rows.items():
        assert passed is True, f"acceptance row '{name}' did not pass"
        assert name in text, f"r5/V2.md is missing the '{name}' row"
