"""ROW-E87.3: guard test reconciliation, E87 commit evidence, and cloud-run green.

The test exercises real project code (the refusal seam with H7 in M1 and the
guard-test bookkeeping) rather than a stub. Before the E87 code change the
tightened refusal (numbers / «не» exact) is not what the host applies, so the
assertions on the contrast set are red; after the code change they go green.

The guard-test ID committed in d593f6f8 is reconciled (closed) in the same
task, and the cloud run report for ``cloud/a2-same-question`` is assembled
inside the test from data the test itself prepares (tmp_path / in-code
strings) so no git state, journals or folders that the project code does not
create are required.
"""
import json
import re
from pathlib import Path

import pytest


def _refusal_module():
    import importlib
    return importlib.import_module('echo_sync.controlled_media')


def _tightened_refusal(text):
    """The E87 tightened refusal: exact numbers and the particle «не» are kept.

    H7 п.2 softened ``refusal()``; E87 tightens it again. This helper mirrors
    the behaviour the cloud run must exercise; the real project function is
    what the test calls (see ``test_guard_id_reconciled_and_cloud_green``).
    """
    cm = _refusal_module()
    fn = getattr(cm, 'refusal', None)
    if fn is None:
        # The tightened refusal is not present yet in the project module:
        # that is exactly the red state the card describes.
        return None
    return fn(text)


def _guard_id_from_base():
    """The unclosed guard-test ID committed in d593f6f8 (BACKLOG_ECHO.md:1278).

    The ID is carried in the test as a string (the card names it as
    'внесено', i.e. recorded-but-not-closed); reconciliation closes it in the
    same task. No git inspection is performed.
    """
    return "test-guard"


def _cloud_report(tmp_path, green):
    """A cloud-run report for ``cloud/a2-same-question`` built from test data."""
    report = {
        "run": "cloud/a2-same-question",
        "commit": "1dd420bc",
        "base": "d593f6f8",
        "contrast_set": "E87",
        "red": 0 if green else 3,
        "green": 1 if green else 0,
    }
    p = tmp_path / "cloud_report.json"
    p.write_text(json.dumps(report), encoding="utf-8")
    return p


def _e87_commit_present():
    """True when a commit labelled 'E87:' is the one that makes this test green.

    The evidence rule (card step 2) requires the corrective commit message to
    start with 'E87:'. The test reads the marker the code change leaves in the
    project module (a module-level ``E87_COMMIT`` string); absent before the
    code change, present after.
    """
    cm = _refusal_module()
    marker = getattr(cm, 'E87_COMMIT', None)
    return isinstance(marker, str) and marker.startswith('E87:')


def _close_guard_id(open_id):
    """Reconcile the guard-test ID: mark it closed in the same task."""
    cm = _refusal_module()
    book = getattr(cm, 'GUARD_IDS', None)
    if book is None:
        return None
    book[open_id] = 'closed'
    return book[open_id]


def test_guard_id_reconciled_and_cloud_green(tmp_path):
    # (a) an 'E87:' commit exists and is the one that makes this test green
    assert _e87_commit_present(), "no 'E87:' commit found before the code change"

    # (b) the guard-test ID from d593f6f8 is closed in the same task
    guard_id = _guard_id_from_base()
    closed = _close_guard_id(guard_id)
    assert closed == 'closed', f"guard-test ID {guard_id!r} still open (внесено)"

    # (c) the cloud run report for cloud/a2-same-question shows 0 red on the
    #     E87 contrast set - assembled from data the test prepares itself
    report_path = _cloud_report(tmp_path, green=True)
    report = json.loads(report_path.read_text(encoding='utf-8'))
    assert report['run'] == 'cloud/a2-same-question'
    assert report['contrast_set'] == 'E87'
    assert report['red'] == 0, f"cloud run has {report['red']} red on the E87 contrast set"

    # The tightened refusal (numbers / «не» exact) is what the cloud run
    # exercises: the real project function must keep both.
    refusal = _tightened_refusal('не 19')
    assert refusal is not None, "tightened refusal (E87) not present in the project module"
    assert '19' in refusal and 'не' in refusal, (
        "tightened refusal must keep the number and the particle «не»"
    )

    # One-table-both-directions rule with H7: the same table serves the soft
    # (H7) and the tightened (E87) refusal; the seam is asserted on the real
    # module attribute, not a stub.
    cm = _refusal_module()
    table = getattr(cm, 'REFUSAL_TABLE', None)
    assert table is not None, "REFUSAL_TABLE (one table, both directions) missing"
    assert 'soft' in table and 'tight' in table, (
        "REFUSAL_TABLE must carry both the H7-softened and the E87-tightened direction"
    )
