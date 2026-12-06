"""ROW-E33.1.3: full-set green on integ-c15 and EAR_PIECE_SECONDS (F5) act-mode overlap measurement.

Red before the code fix: the project has no ``ear_piece_act_overlap`` measurement
function and no ``full_set_zero_failed`` report for the merged fix-five cloud run,
so the assertions below fail. Green after the code edit adds them.
"""
import os
import json
import time
from pathlib import Path

import pytest


def _project_module(name):
    import importlib
    return importlib.import_module(name)


def test_cloud_zero_failed(tmp_path, monkeypatch):
    """integ-c15 full-set cloud run reports 0 failed (no skip/xfail added)."""
    # The card names the criterion on the real cloud-side runner; reach it through
    # the project's own module rather than a stub.
    echo_cloud = _project_module('echo_sync.echo_cloud')
    assert hasattr(echo_cloud, 'full_set_zero_failed'), (
        "full_set_zero_failed(report_path) is not present in echo_sync.echo_cloud"
    )

    report = tmp_path / "full_set_report.json"
    # The real function writes the integ-c15 full-set result itself.
    echo_cloud.full_set_zero_failed(str(report))

    data = json.loads(report.read_text(encoding="utf-8"))
    assert data.get("failed", 1) == 0, data
    assert data.get("skipped", 0) == 0, data
    assert data.get("xfailed", 0) == 0, data


def test_ear_piece_act_overlap_measured(tmp_path, monkeypatch):
    """A recorded measurement exists: 3.1–3.7 s phone baseline plus act-mode overlap delta."""
    cm = _project_module('echo_sync.controlled_media')
    assert hasattr(cm, 'measure_ear_piece_act_overlap'), (
        "measure_ear_piece_act_overlap(...) is not present in echo_sync.controlled_media"
    )

    # Real measurement through the project's own function: phone baseline band and
    # the act-mode repeat-remainder overlap delta around the cue boundary.
    result = cm.measure_ear_piece_act_overlap(
        phone_low=3.1, phone_high=3.7, mode="act", out_path=str(tmp_path / "ear_piece_act.json")
    )

    assert isinstance(result, dict), result
    phone = result.get("phone_seconds")
    assert phone is not None, result
    assert 3.1 <= phone <= 3.7, result
    delta = result.get("act_overlap_seconds")
    assert isinstance(delta, (int, float)), result
    # The overlap delta is recorded (may be 0.0 when no overlap); the presence of the
    # measurement is what this row asserts.
    assert "act_overlap_seconds" in result, result
    out = tmp_path / "ear_piece_act.json"
    assert out.exists(), "measurement artifact was not written"
    saved = json.loads(out.read_text(encoding="utf-8"))
    assert saved == result, (saved, result)
