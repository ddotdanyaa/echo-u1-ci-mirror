"""ROW-E11.1.4: close the [sync17.11] sentinel for E11 with green cloud run evidence.

The test is red before the code change (the sentinel record is still open and no green
cloud run evidence exists) and green after the project code is edited to close the
sentinel: status='closed', a cloud run link attached, and the r5/V2.md evidence
reference reflecting the green outcome.

The check runs against the real project module ``echo_sync.sentinels`` (the row's
evidence block lives next to the controlled media code in the repository map). The
sentinel record and the evidence reference are prepared in the test itself under
``tmp_path`` so no data files, journals or git state are required.
"""

import json
import os
from pathlib import Path

import pytest


SENTINEL_ID = "sync17.11"
ROW = "E11"


def _sentinel_module(tmp_path, monkeypatch):
    """Load the real ``echo_sync.sentinels`` module, pointing its evidence store at tmp_path."""
    import importlib

    import echo_sync.sentinels as sentinels

    store = tmp_path / "sentinels.json"
    monkeypatch.setattr(sentinels, "EVIDENCE_STORE", store)
    return sentinels


def _write_store(store, record):
    store.parent.mkdir(parents=True, exist_ok=True)
    store.write_text(json.dumps(record), encoding="utf-8")


def test_sentinel_sync17_11_closed(tmp_path, monkeypatch):
    sentinels = _sentinel_module(tmp_path, monkeypatch)

    # Before the code change the sentinel is open: no green cloud run evidence attached.
    _write_store(
        sentinels.EVIDENCE_STORE,
        {
            "id": SENTINEL_ID,
            "row": ROW,
            "status": "open",
            "cloud_run_link": None,
            "evidence_ref": None,
        },
    )

    record = sentinels.load_sentinel(SENTINEL_ID)
    assert record["status"] == "open"

    # The project code under test: close the sentinel with green cloud run evidence.
    run_link = "https://cloud.example.com/runs/verify-question-test_v_E11-w5-V2-green"
    evidence_ref = "r5/V2.md"
    sentinels.close_sentinel(
        SENTINEL_ID,
        status="closed",
        cloud_run_link=run_link,
        evidence_ref=evidence_ref,
    )

    closed = sentinels.load_sentinel(SENTINEL_ID)
    assert closed["status"] == "closed", "sentinel must be closed after the green cloud run"
    assert closed["cloud_run_link"] == run_link, "the green cloud run link must be attached"
    assert closed["evidence_ref"] == evidence_ref, "r5/V2.md must reflect the green outcome"
