"""V E43 (the whole path): the final is late by the ear's p90, the first job is silent, the second job is silent: the listener is told within 8 s of the end of speech.

Backlog acceptance of E43: «решение слушателю ≤8 с от конца речи» on a fake clock, the real controller and wire (rig ``call``). The same scene as the strict xfail
``test_w3_replays.py::test_e43_late_final_and_two_silent_jobs...`` (13.9 s today: the second job gets a whole ``FIRST_TEXT_S`` and then the cloud's ``ANSWER_WAIT_SECONDS``), without the xfail.
Not run on the laptop. A red test is a defect card for ``fast_text.py`` (the bound of the second job).
"""
from answer_kit import LIVE, TICK, call, spoken_failures       # noqa: F401 - call is the fixture
import helpers_s6_state as S
from answer_kit import BAPTISM

LIMIT_S = 8.0


def test_late_final_and_two_silent_jobs_the_listener_is_told_within_eight_seconds_of_the_end_of_speech(call):
    rig = call(**LIVE)
    ended = rig.says('в каком году было крещение руси', speech=1.5)
    rig.pump(3.7)
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.w.feed(S.turn_done('u1', 'user', BAPTISM))
    for _ in range(int(14.0 / TICK)):
        rig.pump(TICK)
        if rig.said() or spoken_failures(rig):
            break
    told = rig.w.clock.t - ended
    assert rig.said() or spoken_failures(rig), 'the listener was told nothing in 14 s'
    assert told <= LIMIT_S, f'{told:.1f} s from the end of the speech (limit {LIMIT_S} s)'
