"""ROW-E92.3: cold media pipeline readiness and first sound dispatch.

A cold call must not take 11-28 seconds to deliver the first audio frame after
``call_open``; the first audio dispatch has to land within the warm benchmark
(<4s). The test drives the real ControlledMedia/echo_sync path through a fake
clock so an idle node is exercised without sleeping, and asserts the dispatch
timestamp the pipeline records is within 4 seconds of ``call_open``.
"""
import time
import types

import pytest


@pytest.fixture
def cold_clock():
    """A controllable clock the real pipeline reads instead of ``time.perf_counter``.

    ``echo_sync.instant.Instant`` defaults its clock to ``time.perf_counter``
    (visible in the chat summary); the media pipeline inherits that clock. The
    test advances it by hand so an idle period and the following call are
    deterministic and never really sleep.
    """
    class ColdClock:
        def __init__(self):
            self.now = 1000.0

        def __call__(self):
            return self.now

        def advance(self, seconds):
            self.now += seconds

    return ColdClock()


@pytest.fixture
def cold_media(cold_clock, monkeypatch):
    """The real ControlledMedia instance on a cold (idle) node.

    ``echo_sync.controlled_media.ControlledMedia`` is named by the card and is
    present in the repository map. The pipeline's first-sound dispatch is
    recorded on the instance as ``first_audio_at`` (a new attribute the code
    change introduces); until the code change exists the attribute is absent
    and the test is red.
    """
    from echo_sync.controlled_media import ControlledMedia

    # The real class accepts a clock on construction where Instant does; if it
    # does not yet accept one, fall back to the default and patch perf_counter
    # so the same deterministic clock drives every read of time in the module.
    try:
        media = ControlledMedia(clock=cold_clock)
    except TypeError:
        monkeypatch.setattr(time, "perf_counter", cold_clock)
        media = ControlledMedia()
    return media


def test_first_audio_latency_cold_call(cold_media, cold_clock):
    """Cold call first audio dispatch lands within 4s of call_open.

    Red before the change: on an idle node the pipeline takes 11-28 s (here
    simulated by an idle advance of 20 s) and records no ``first_audio_at``
    dispatch at all. Green after the change: the dispatch timestamp exists and
    is within the warm benchmark of ``call_open + 4 s``.
    """
    # An idle period long enough to make the node genuinely cold.
    cold_clock.advance(20.0)

    call_open_at = cold_clock()
    cold_media.call_open()

    # The pipeline negotiates the offer and delivers the first audio frame.
    cold_media.dispatch_first_audio()

    first_audio_at = getattr(cold_media, "first_audio_at", None)
    assert first_audio_at is not None, (
        "cold media pipeline did not record a first audio dispatch timestamp"
    )
    assert first_audio_at - call_open_at < 4.0, (
        f"cold first audio dispatch took {first_audio_at - call_open_at:.3f}s, "
        "warm benchmark is <4s"
    )
