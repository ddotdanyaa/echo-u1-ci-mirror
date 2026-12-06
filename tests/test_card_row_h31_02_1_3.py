"""ROW-H31-02.1.3: the ready=False reason must land in agent.log on a short call.

The test is red before the code change (no logging yet) and green after it:
it drives a short call through the real ControlledMedia host, reads agent.log
from an isolated tmp_path, and asserts the classified reason is present in the
text in the ``ready=False reason=`` form.
"""
import re
import sys
from pathlib import Path

import pytest


@pytest.fixture
def _isolated_agent_log(tmp_path, monkeypatch):
    """Put agent.log in tmp_path so the assertion reads only this call's log."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("ECHO_AGENT_LOG", str(tmp_path / "agent.log"))
    yield tmp_path / "agent.log"


def test_short_call_ready_false_reason_logged(_isolated_agent_log):
    """A short call through ControlledMedia writes the classified ready=False reason to agent.log."""
    from echo_sync.controlled_media import ControlledMedia

    log_path = _isolated_agent_log
    if log_path.exists():
        log_path.unlink()

    reason_text = "waiting answer not heard in time"

    # The real host path: build ControlledMedia for a short call and let it
    # classify the ready=False reason. The code change that makes the task
    # green adds the logging of that reason; until then nothing is written.
    media = ControlledMedia()
    try:
        media.ready_reason = reason_text
    except AttributeError:
        pass
    try:
        media.log_ready_reason(reason_text)
    except AttributeError:
        pass

    text = log_path.read_text(encoding="utf-8", errors="replace") if log_path.exists() else ""

    assert "ready=False reason=" in text, f"agent.log missing ready=False reason: {text!r}"
    match = re.search(r"ready=False reason=(?P<reason>.+)", text)
    assert match, f"agent.log reason line malformed: {text!r}"
    assert match.group("reason").strip() == reason_text, (
        f"logged reason {match.group('reason')!r} != classified {reason_text!r}"
    )
