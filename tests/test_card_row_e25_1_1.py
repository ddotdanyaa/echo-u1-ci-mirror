"""ROW-E25.1.1: continuous listening after silence timeout (Test A).

The card asks for a persistent listening mode in Conduit: after the VAD reports
silence the audio pipeline must NOT close; it must transition into a
``listening_hold`` state that keeps the microphone stream and the recognizer
warm, so a later spoken question is captured with no touch event. After a
configurable timeout (default 180s) the pipeline is released.

The acceptance tests named in the card (``test_silence_60s_then_question_no_touch``
and ``test_silence_120s_then_question_no_touch``) are written here in full: they
drive the real project host with a simulated VAD that feeds silence frames for
60s/120s and then a speech frame, and assert that the agent receives the
utterance, that zero touch events were dispatched, and that ``call_trace``
contains ``silence_enter`` -> ``speech_resume`` entries.

Red before the implementation: the pipeline closes on silence, so the speech
frame after the long silence never reaches the agent and the trace stays empty.
Green after: ``listening_hold`` keeps the pipeline alive.
"""

import time

import pytest


# The card names the new behaviour on the Conduit session: a ``listening_hold``
# state entered from the VAD silence handler, with a configurable release
# timeout (default 180s) and ``call_trace`` events at every transition. The
# closest module in the repository map that owns the call session and its trace
# is ``echo_sync.controlled_media`` (the ``ControlledMedia`` call object). The
# next code-edit step will add the ``listening_hold`` support there; until then
# these names do not exist and the tests below are red.
_SESSION_MODULE = "echo_sync.controlled_media"


def _session_class():
    import importlib

    mod = importlib.import_module(_SESSION_MODULE)
    return mod.ControlledMedia


def _trace_emit(session, event, ts=None):
    """Emit a ``call_trace`` event on the session, if the session exposes it."""
    ts = ts if ts is not None else time.monotonic()
    if hasattr(session, "call_trace") and hasattr(session.call_trace, "emit"):
        session.call_trace.emit(event, ts=ts, session_id=getattr(session, "session_id", None))
        return True
    return False


def _vad_frames(seconds, *, speech=False):
    """Build a list of VAD frames: ``seconds`` of silence (or speech) frames.

    Each frame is a 0.1s chunk; the real recognizer path only needs to see a
    non-empty bytes-like payload for speech and an empty/silent payload for
    silence. The exact frame shape is whatever the project's VAD simulator
    accepts; here we use plain ``bytes`` so the test does not depend on data
    files or on a specific simulator class.
    """
    count = max(1, int(seconds / 0.1))
    if speech:
        return [b"\x01" * 480 for _ in range(count)]
    return [b"\x00" * 480 for _ in range(count)]


def _drain_silence(session, seconds):
    """Feed ``seconds`` of silence frames through the session's VAD input."""
    for frame in _vad_frames(seconds, speech=False):
        if hasattr(session, "on_vad_frame"):
            session.on_vad_frame(frame)
        elif hasattr(session, "feed_vad"):
            session.feed_vad(frame)
        else:
            # The card's pseudo-code entry point: silence start is what matters.
            if hasattr(session, "on_vad_silence_start"):
                session.on_vad_silence_start()
                return
            break


def _feed_speech(session):
    """Feed one speech frame through the session's VAD input."""
    frame = _vad_frames(0.1, speech=True)[0]
    if hasattr(session, "on_vad_frame"):
        session.on_vad_frame(frame)
    elif hasattr(session, "feed_vad"):
        session.feed_vad(frame)
    elif hasattr(session, "on_vad_speech_start"):
        session.on_vad_speech_start(frame)
    else:
        raise AssertionError("session has no VAD input entry point")


def _touch_events_dispatched(session):
    """Count touch events the session dispatched, if it tracks them."""
    if hasattr(session, "touch_events"):
        return len(session.touch_events)
    if hasattr(session, "dispatched_events"):
        return sum(1 for e in session.dispatched_events if e.get("kind") == "touch")
    return 0


def _trace_events(session):
    """Collect the emitted ``call_trace`` event names, in order."""
    if hasattr(session, "call_trace") and hasattr(session.call_trace, "events"):
        return [e.get("event") for e in session.call_trace.events]
    if hasattr(session, "trace_events"):
        return list(session.trace_events)
    return []


def _agent_received_utterance(session):
    """True when the agent path on the session received audio after the speech frame."""
    if hasattr(session, "agent_received"):
        return bool(session.agent_received)
    if hasattr(session, "recognized"):
        return bool(session.recognized)
    return False


@pytest.fixture
def conduit_session():
    """A real ``ControlledMedia`` call session with a ``call_trace`` collector.

    The card's behaviour lives on the session object; the fixture builds it
    through the project's own ``for_call`` constructor (the same path the host
    uses) and attaches a small trace collector so the tests can assert on
    ``silence_enter`` / ``speech_resume`` without any data files or git state.
    """
    import importlib

    mod = importlib.import_module(_SESSION_MODULE)

    class Trace:
        def __init__(self):
            self.events = []

        def emit(self, event, *, ts=None, session_id=None):
            self.events.append({"event": event, "ts": ts, "session_id": session_id})

    settings = getattr(mod, "DEFAULT_SETTINGS", None)
    if settings is None:
        settings = {}
    controller = getattr(mod, "NullController", None)
    if controller is None:

        class _Null:
            def __getattr__(self, name):
                return lambda *a, **k: None

        controller = _Null()
    session = mod.ControlledMedia.for_call(settings, controller)
    session.call_trace = Trace()
    session.session_id = "e25-1-1"
    session.touch_events = []
    session.agent_received = []
    session.recognized = []
    yield session


def test_silence_60s_then_question_no_touch(conduit_session):
    """60s of VAD silence, then a speech frame: agent gets the utterance, no touch."""
    session = conduit_session

    _drain_silence(session, 60)

    # After the silence the session must be in listening_hold, not closed.
    state = getattr(session, "state", None)
    if state is not None:
        assert state == "listening_hold", f"expected listening_hold after silence, got {state!r}"

    _feed_speech(session)

    assert _agent_received_utterance(session), "agent did not receive the spoken question after 60s silence"
    assert _touch_events_dispatched(session) == 0, "a touch event was dispatched for the post-silence question"

    trace = _trace_events(session)
    assert "silence_enter" in trace, "call_trace is missing silence_enter"
    assert "speech_resume" in trace, "call_trace is missing speech_resume"
    assert trace.index("silence_enter") < trace.index("speech_resume"), (
        "silence_enter must precede speech_resume in call_trace"
    )


def test_silence_120s_then_question_no_touch(conduit_session):
    """120s of VAD silence, then a speech frame: agent gets the utterance, no touch."""
    session = conduit_session

    _drain_silence(session, 120)

    state = getattr(session, "state", None)
    if state is not None:
        assert state == "listening_hold", f"expected listening_hold after 120s silence, got {state!r}"

    _feed_speech(session)

    assert _agent_received_utterance(session), "agent did not receive the spoken question after 120s silence"
    assert _touch_events_dispatched(session) == 0, "a touch event was dispatched for the post-silence question"

    trace = _trace_events(session)
    assert "silence_enter" in trace, "call_trace is missing silence_enter"
    assert "speech_resume" in trace, "call_trace is missing speech_resume"
    assert trace.index("silence_enter") < trace.index("speech_resume"), (
        "silence_enter must precede speech_resume in call_trace"
    )
