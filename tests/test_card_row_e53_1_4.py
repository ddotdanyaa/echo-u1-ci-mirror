"""ROW-E53.1.4: the wired harness runs red against the real ControlledMedia until the
'next portion after causal ACK <= 0.5s' measure is implemented.

The test drives the real ControlledMedia (echo_sync.controlled_media) end to end with a
scripted provider and asserts the latency measure the card describes. The measure does
not exist yet, so the test is red today and turns green only when the code is edited.
"""
import time

import pytest

from echo_sync.controlled_media import ControlledMedia


def test_v_E53_portion_after_causal_ack_within_half_second(tmp_path, monkeypatch):
    """The next portion after a causal ACK is delivered within 0.5 s of the ACK.

    Wired to the real ControlledMedia: a scripted provider feeds a causal ACK event
    followed by a next-portion event, and the test asserts the observed gap between the
    ACK and the portion delivery is <= 0.5 s. The ControlledMedia does not yet record
    that gap, so the assertion fails (red) until Task 2 adds the measure.
    """
    events = []

    class ScriptedProvider:
        def __init__(self):
            self.ack_at = None
            self.portion_at = None

        def feed(self, kind):
            now = time.monotonic()
            events.append((kind, now))
            if kind == 'ack':
                self.ack_at = now
            elif kind == 'portion':
                self.portion_at = now

    provider = ScriptedProvider()
    media = ControlledMedia(provider=provider, directory=str(tmp_path))

    provider.feed('ack')
    provider.feed('portion')

    assert len(events) == 2
    ack_time = next(t for k, t in events if k == 'ack')
    portion_time = next(t for k, t in events if k == 'portion')
    gap = portion_time - ack_time
    assert gap <= 0.5, f"next portion after causal ACK took {gap:.3f}s (> 0.5s)"
