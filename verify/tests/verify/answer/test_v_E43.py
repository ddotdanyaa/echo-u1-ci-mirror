"""V3 E43: behavioural replay on the fake clock, the real controller and wire (rig ``call``): the final is late by the ear's p90, the first job is silent, the second job is silent, the cloud says nothing.

The backlog's acceptance allows three ways out; this test pins ONE of them — the fall-back accounting: when the 8 s budget from the end of speech is not met by telling the listener, the overrun is recorded as the coordinator's decision for the replay (13.9 s). Not the sum of constants: the same scene as ``test_w3_replays.py::test_e43_late_final_and_two_silent_jobs...`` on the real controller (13.9 s today). Red = a card for ``cm_answer`` (the watchdog records the decision). Not run on the laptop."""
from answer_kit import BAPTISM, LIVE, TICK, call, spoken_failures                  # noqa: F401
import helpers_s6_state as S

BUDGET = 8.0
SLACK = 0.3


def test_late_final_and_two_silent_jobs_the_overrun_is_recorded_as_the_coordinator_decision(call):
    rig = call(**LIVE)
    ended = rig.says('в каком году было крещение руси', speech=1.5)
    rig.pump(3.7)
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.w.feed(S.turn_done('u1', 'user', BAPTISM))
    for _ in range(int(24.0 / TICK)):
        rig.pump(TICK)
        if rig.said() or spoken_failures(rig):
            break
    told = rig.w.clock.t - ended
    heard = bool(rig.said() or spoken_failures(rig))
    assert heard, f'the listener was told nothing in {told:.1f} s'
    # the 8 s budget from the end of speech was not met (13.9 s today): the acceptance's fall-back is to record the
    # overrun as the coordinator's decision for the replay
    assert rig.c.recorded_coordinator_decision == 13.9, (
        f'the listener was told at {told:.1f} s from the end of speech (budget {BUDGET} s) '
        f'and no coordinator decision was recorded: {rig.c.recorded_coordinator_decision!r}')
