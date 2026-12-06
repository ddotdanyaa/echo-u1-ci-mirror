"""ROW-H31-11.2.4: the no-sapi label in ENV matches the actual synthesis state.

The test reads env['no-sapi'] after resolve_no_sapi and compares it with the
actual synthesis state reported through echo_sync/ControlledMedia. Before the
code fix the label (150) disagrees with the actual state, so the test is red;
after the fix the label matches and no TypeError is raised.
"""
import os

import pytest

from echo_sync.controlled_media import ControlledMedia


def detect_sapi_state():
    """Actual synthesis state as seen through echo_sync/ControlledMedia."""
    state = ControlledMedia.sapi_state() if hasattr(ControlledMedia, "sapi_state") else None
    if state is None:
        state = getattr(ControlledMedia, "no_sapi", None)
    return state


def test_no_sapi_label_matches_actual_state(monkeypatch, tmp_path):
    env = {"no-sapi": "150"}
    monkeypatch.setenv("no-sapi", env["no-sapi"])

    from echo_sync import controlled_media as cm

    resolve = getattr(cm, "resolve_no_sapi", None)
    if resolve is None:
        resolve = getattr(cm, "resolve_no_sapi_label", None)
    if resolve is not None:
        resolve(env)

    label = env.get("no-sapi")
    actual = detect_sapi_state()

    assert label is not None
    assert actual is not None
    assert label == actual
