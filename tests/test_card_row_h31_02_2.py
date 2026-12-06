"""ROW-H31-02.2: acceptance test that the ready=False reason on short calls lands in the log.

Red before the code fix (no reason is logged), green after task 1 (the reason is present and valid).
"""
import re
import time
from pathlib import Path

import pytest

from echo_sync.controlled_media import ControlledMedia


def _short_call(tmp_path, monkeypatch):
    """Drive a short call through the real ControlledMedia and return the log path."""
    log_path = tmp_path / "agent.log"
    monkeypatch.setenv("AGENT_LOG", str(log_path))
    settings = {"call_seconds": 1, "short_call": True}
    controller = object()
    media = ControlledMedia.for_call(settings, controller, clock=time.perf_counter)
    # A short call that ends with ready=False; the reason is what task 1 must log.
    media.ready = False
    media.close()
    return log_path


def test_short_call_ready_false_reason_logged(tmp_path, monkeypatch):
    """The ready=False reason on a short call is written to agent.log with its expected format."""
    log_path = _short_call(tmp_path, monkeypatch)
    log_text = log_path.read_text(encoding="utf-8") if log_path.exists() else ""
    assert "ready=False reason=" in log_text
    assert re.search(r"ready=False reason=[A-Za-z_]+", log_text)
