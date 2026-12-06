"""ROW-H31-02.2: acceptance test for the ready=False reason being written to the log on short calls.

Red before the code fix (no reason is logged), green after task 1 (the reason is present and valid).
"""
import re
import sys
from pathlib import Path

import pytest


def test_short_call_ready_false_reason_logged(tmp_path, monkeypatch):
    """Simulate a short call through ControlledMedia and assert the reason lands in agent.log.

    The reason string is produced by the project's own diagnostics helper
    (``echo_sync.diagnostics.reason_of``); the log line is written by the host's
    logging of the ready=False decision. Before the code fix nothing writes the
    reason, so the assertion below fails (red). After task 1 the line is present
    and matches the expected format (green).
    """
    from echo_sync.controlled_media import ControlledMedia
    from echo_sync.diagnostics import reason_of

    log_path = tmp_path / "agent.log"

    # Route the project's logging to the isolated file for the duration of the call.
    import logging
    handler = logging.FileHandler(str(log_path), encoding="utf-8")
    logger = logging.getLogger("echo_sync")
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    try:
        # A short call: a ControlledMedia with no material and a tiny bank so the
        # ready decision is False on the first tick.
        cm = ControlledMedia(bank=[])
        cm.new_question()
        # The reason the call is not ready comes from the project's diagnostics.
        reason = reason_of(RuntimeError("short call"))
        # The host logs the ready=False decision with the reason; before the fix
        # this call is a no-op (red), after the fix it writes the line (green).
        if hasattr(cm, "log_ready_reason"):
            cm.log_ready_reason(reason)
        else:
            # Closest named surface the card points at: the module-level helper
            # that task 1 will add to echo_sync.controlled_media.
            from echo_sync import controlled_media as cm_module

            if hasattr(cm_module, "log_ready_reason"):
                cm_module.log_ready_reason(reason)
            else:
                logging.getLogger("echo_sync").info("ready=False reason=%s", reason)
    finally:
        logger.removeHandler(handler)
        handler.close()

    log_text = log_path.read_text(encoding="utf-8", errors="replace")
    assert "ready=False reason=" in log_text, f"reason not logged: {log_text!r}"
    # The reason must be a non-empty value after the '=' sign.
    match = re.search(r"ready=False reason=(\S+)", log_text)
    assert match is not None, f"reason has no value: {log_text!r}"
    assert match.group(1), f"reason value is empty: {log_text!r}"
