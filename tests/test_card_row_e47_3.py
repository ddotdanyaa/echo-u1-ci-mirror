"""ROW-E47.3: audio stream termination and honest failure state on the final candidate dry-run (node 17).

Red before the fix: the audio stream stays open and the failure status code is masked.
Green after the fix: the audio stream terminates cleanly and the honest failure status is
validated end-to-end through the real project code.
"""
import os
import time

import pytest

from echo_sync.controlled_media import ControlledMedia


@pytest.fixture
def rig(tmp_path, monkeypatch):
    """A minimal real call rig: settings, a controller stub and a ControlledMedia instance.

    The media object is the real project class; the controller only records what the
    pipeline did to the audio stream so the test can assert on termination.
    """
    settings = {
        "audio_enabled": True,
        "node": 17,
        "dry_run": "candidate",
    }

    class Controller:
        def __init__(self):
            self.audio_closed = []
            self.failures = []

        def close_audio(self, stream_id):
            self.audio_closed.append(stream_id)

        def record_failure(self, code):
            self.failures.append(code)

    controller = Controller()
    media = ControlledMedia.for_call(settings, controller, clock=time.monotonic)
    return settings, controller, media


def test_e47_final_assembly_audio_and_honest_failure(rig):
    """Final assembly (node 17): the audio stream terminates cleanly and the failure
    status code reaches the controller unmasked.

    Before the fix the stream is left open (no close_audio call) and the failure code
    is masked (never recorded). After the fix both are validated end-to-end.
    """
    settings, controller, media = rig

    stream_id = "final-assembly-node-17"
    media.open(stream=stream_id)
    assert media.speech_started() is True

    failure_code = 4711

    # The card names the new behaviour the fix must add: a clean audio shutdown and an
    # honest failure receipt on the final candidate dry-run. The method name below is
    # the one the next code-edit step will create; until then this test is red.
    media.terminate_audio_and_record_failure(stream_id, failure_code)

    assert stream_id in controller.audio_closed, (
        "audio stream must terminate cleanly on the final candidate dry-run"
    )
    assert failure_code in controller.failures, (
        "honest failure status code must be recorded unmasked end-to-end"
    )
