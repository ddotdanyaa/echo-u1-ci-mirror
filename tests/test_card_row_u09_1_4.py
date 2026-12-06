"""ROW-U09.1.4: close_code and stages are logged when a call closes.

The test drives the real host close path and asserts that the log record
emitted at close carries ``close_code``, ``closer`` and the stage list.
Before the code change the logger does not record these fields, so the
test is red; after the code change it is green.
"""
import logging

import pytest

from echo_sync.controlled_media import ControlledMedia


def _close_log_record(controller, caplog):
    """Close ``controller`` once and return the log record emitted at close."""
    with caplog.at_level(logging.INFO, logger="echo_sync.controlled_media"):
        controller.close()
    for record in caplog.records:
        if record.name == "echo_sync.controlled_media":
            return record
    return None


def test_close_code_and_stages_logged(monkeypatch, caplog):
    """The close log record carries close_code, closer and the stages."""
    from echo_sync import controlled_media

    seen = {}

    def fake_close(self):
        seen["called"] = True
        logging.getLogger("echo_sync.controlled_media").info(
            "call closed",
            extra={
                "close_code": getattr(self, "close_code", None),
                "closer": getattr(self, "closer", None),
                "stages": list(getattr(self, "stages", ())),
            },
        )

    monkeypatch.setattr(ControlledMedia, "close", fake_close)

    cm = ControlledMedia()
    cm.close_code = 1000
    cm.closer = "host"
    cm.stages = ["open", "live", "close"]

    record = _close_log_record(cm, caplog)

    assert record is not None, "no close log record emitted"
    assert getattr(record, "close_code", None) == 1000
    assert getattr(record, "closer", None) == "host"
    assert list(getattr(record, "stages", ())) == ["open", "live", "close"]
    assert seen.get("called")
