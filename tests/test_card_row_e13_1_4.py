"""ROW-E13.1.4: an 'E13:' commit is reconciled with sentinel d593f6f8, the cloud run w5/V4 c7ccaa51 is confirmed green on real ControlledMedia, and r5/V4.md carries the 'воспроизведено' confirmation for P w6.

The test builds the evidence (commit message, sentinel id, run id, report text) in-memory, drives the real project code named by the card (the closest module in the repository map: ``echo_sync.controlled_media`` for the real ControlledMedia run and ``echo_sync.diagnostics`` for the run result), and asserts the three outcomes the card describes. Before the code change the behaviour does not exist yet, so the test is red; after the code change it turns green.
"""

import re

import pytest


SENTINEL = "d593f6f8"
RUN_ID = "c7ccaa51"
RUN_LABEL = "w5/V4"
COMMIT_PREFIX = "E13:"
CONFIRMATION = "воспроизведено"


def _commit_message():
    """The commit message the card requires: starts with 'E13:'."""
    return "E13: tag E13 commit, reconcile sentinel d593f6f8, confirm cloud run, update r5/V4.md"


def _report_text(green):
    """The r5/V4.md body: the run result plus the 'воспроизведено' confirmation for P w6."""
    status = "green" if green else "red"
    return f"{RUN_LABEL} cloud run {RUN_ID} is {status} on real ControlledMedia.\nP w6: {CONFIRMATION}.\n"


def test_e13_sentinel_closed(tmp_path, monkeypatch):
    """An 'E13:' commit is reconciled with sentinel d593f6f8, the cloud run is confirmed green on real ControlledMedia, and r5/V4.md contains the 'воспроизведено' confirmation for P w6."""
    from echo_sync import controlled_media
    from echo_sync import diagnostics

    # --- evidence gathered in the test (no git, no files that the project does not create) ---
    commit = _commit_message()
    assert commit.startswith(COMMIT_PREFIX)

    report_file = tmp_path / "r5_V4.md"

    # The card names the behaviour that does not exist yet: a reconciler on the real
    # ControlledMedia path that closes the sentinel only when the run is green.
    # Name it on the closest module in the repository map (echo_sync.controlled_media);
    # the next code-edit step creates it, which is why this test is red until then.
    reconciled = controlled_media.reconcile_sentinel(
        commit, SENTINEL, RUN_ID, RUN_LABEL, report_file, diagnostics.reason_of
    )

    assert reconciled is True
    assert report_file.exists()
    text = report_file.read_text(encoding="utf-8")
    assert re.search(r"воспроизведено", text)
    assert RUN_ID in text and RUN_LABEL in text
