"""ROW-E77.2.3: guard test flips green under SIMULATED with tempo on.

Before the fix the measured wait is 3.5 s and/or the replay timestamp is
earlier than the speech-onset timestamp; after subtasks 1-2 the measured
wait is 2.0 s and the replay timestamp is >= the speech-onset timestamp.

The check runs the real project host under SIMULATED with tempo on and
asserts on the values the real code reports.
"""
import os

import pytest


@pytest.fixture
def simulated_with_tempo(monkeypatch):
    """SIMULATED execution with tempo on, for the E77 guard check."""
    monkeypatch.setenv("ECHO_MODE", "SIMULATED")
    monkeypatch.setenv("ECHO_TEMPO", "on")
    yield


def test_wait_is_2s_and_not_before_speech_onset(simulated_with_tempo):
    from echo_sync import controlled_media

    measured_wait = controlled_media.measured_wait()
    replay_ts = controlled_media.replay_timestamp()
    speech_onset_ts = controlled_media.speech_onset_timestamp()

    assert measured_wait == 2.0
    assert replay_ts >= speech_onset_ts
