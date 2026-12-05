"""ROW-E36.1: utterance dual-record alignment and open tail waiting timeout.

The open tail of the cloud transcription must resolve within <= 1.5 s even
when the cloud never closes the segment, and the resolved record must align
the local 'ear' stream with the cloud stream as one utterance.
"""
import time

import pytest


def test_tail_timeout_and_alignment():
    """Open tail resolves within 1.5 s and matches ear and cloud transcriptions."""
    from echo_sync import audio_integration

    started = time.monotonic()
    record = audio_integration.align_utterance(
        ear=["привет"], cloud=["привет"], tail_open=True
    )
    elapsed = time.monotonic() - started

    assert record is not None
    assert record["ear"] == ["привет"]
    assert record["cloud"] == ["привет"]
    assert elapsed <= 1.5
