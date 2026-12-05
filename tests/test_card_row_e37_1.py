"""ROW-E37.1: R1 fake-clock replay guard — no audio cut before final cloud over prompt.

Проверка: pytest::tests/verify/legacy/test_v_E37.py::test_r1_fake_clock_no_cut_before_final
mirrored here as the card's acceptance gate on fake clocks.

'готово, когда' R1 clause: fake clocks, ear 0.5-0.9, cloud start 1.5 -> wait cancel.
До правки кода — RED (audio cut / early cancel на R1 replay); после — GREEN.
Run through real ControlledMedia and the w5/V5 8379fd1c cloud run; red result = open card per r5/V5.md.
⟦OWNER_WORDS.md:N⟧
"""

import pytest

from echo_sync.controlled_media import ControlledMedia
from echo_sync.call_trace import CallTrace
from tests.helpers_s6_state import FakeClock, turn_created, turn_done


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def trace(clock):
    # directory=None keeps no file; the duplex numbers are still handed to the agent log on close()
    return CallTrace(directory=None, call_id='r1-e37', clock=clock.now)


def test_r1_fake_clock_no_cut_before_final(tmp_path, clock, trace, no_lead):
    """R1: a short command injected during the prompt must not truncate audio before the final cloud.

    Fake clock advances: t0 prompt start, ear window 0.5-0.9, cloud speech start 1.5.
    The lead is taken out of this scene only (no_lead); the guard under test is the replay side.
    """
    trace.open(call='r1-e37')

    # real ControlledMedia driven by the injected fake clock (epoch-stamped repeat_at, U20-S4)
    media = ControlledMedia(tmp_path / 'controlled-state.sqlite3', session_id='r1-e37',
                            clock=clock.now)
    media.trace_note = trace

    # t0: prompt start
    clock.advance(0.0)
    media.provider(turn_created('p1', 'assistant', ''))

    # ear window 0.5-0.9: the short command arrives while the prompt is still speaking
    clock.advance(0.5)
    media.provider(turn_created('e1', 'user', 'готово'))
    clock.advance(0.4)
    media.provider(turn_done('e1', 'user', 'готово'))

    # cloud speech start 1.5 — the final cloud has NOT arrived yet
    clock.advance(0.6)
    media.provider({'type': 'input_audio_buffer.speech_started'})

    # guard d593f6f8: the audio buffer is never truncated before the final cloud arrival
    assert not trace.audio_cut_before_final_cloud(), (
        'R1 replay cut audio before the final cloud over the prompt'
    )

    # guard: cancel is waited for, not fired early
    assert trace.cancel_waited(), 'R1 replay fired cancel early instead of waiting'
