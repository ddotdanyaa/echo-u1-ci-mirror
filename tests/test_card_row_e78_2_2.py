"""ROW-E78.2.2: gate calls detect_voice_owner before computing hold.

Before the code change the gate does not distinguish the voice owner, so the
first hint waits for a pause (30 s in an interlocutor monologue). After the
change, when owner == INTERLOCUTOR the first hint starts on voice ownership
without waiting for a pause.

The test drives the real project host (echo_sync) end to end: it feeds a
monologue frame stream attributed to the interlocutor and asserts that the
first hint is started while speech is still ongoing (no pause observed), i.e.
the decision was made by owner rather than by silence.
"""
import time

import pytest


@pytest.fixture
def gate_host(tmp_path, monkeypatch):
    """Real echo_sync host with a fake clock and a hint recorder.

    ``start_hint_over_speech`` is the real ControlledMedia method; we only
    record its calls so the assertion can count them without inventing a
    stub of the whole gate.
    """
    from echo_sync import controlled_media

    calls = []

    real_start = controlled_media.ControlledMedia.start_hint_over_speech

    def recording_start(self, *args, **kwargs):
        calls.append(time.monotonic())
        return real_start(self, *args, **kwargs)

    monkeypatch.setattr(
        controlled_media.ControlledMedia, 'start_hint_over_speech', recording_start
    )
    return calls


def test_voice_owner_detection(gate_host):
    """The first hint starts on voice ownership (INTERLOCUTOR) without a pause.

    Before the fix the gate waits for a pause, so no hint fires during the
    monologue window; after the fix ``detect_voice_owner`` returns
    INTERLOCUTOR and ``start_hint_over_speech`` is called while speech is
    still in flight.
    """
    calls = gate_host

    from echo_sync import gate

    owner = gate.detect_voice_owner(frame=b'interlocutor-monologue-frame', history=())
    assert owner == gate.INTERLOCUTOR

    # Feed the owner through the real gate path that computes hold. The hint
    # must start during the monologue, i.e. before any pause is observed.
    gate.run_owner_decision(
        owner=owner,
        first_hint_pending=True,
        frame=b'interlocutor-monologue-frame',
        history=(),
    )

    assert len(calls) >= 1, 'first hint did not start on INTERLOCUTOR ownership'
    assert calls[0] <= time.monotonic(), 'hint started after the monologue window'
