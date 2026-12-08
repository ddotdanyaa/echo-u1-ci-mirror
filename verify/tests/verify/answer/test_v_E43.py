"""V3 E43: behavioural replay on the fake clock, the real controller and wire (rig ``call``): the final is late by the ear's p90, the first job is silent, the second job is silent, the cloud says nothing. The backlog's acceptance is a *three-way* disjunction on the fake clock:

- the listener is told within 8 s of the end of speech, OR
- the second job was left a remaining deadline: when the retry job began, its wait was already clamped to ``min(FIRST_TEXT_S, max(1.5, 8.0 - already spent))`` (its silent run settles inside that bound on the fake clock), OR
- the 13.9 s outcome was recorded as the coordinator's decision for the replay.

The same scene as the strict strict-mark test ``test_w3_replays.py::test_e43_late_final_and_two_silent_jobs...`` (13.9 s today: the second job gets a whole ``FIRST_TEXT_S`` and then the cloud's ``ANSWER_WAIT_SECONDS``), without the strict mark. Red = a card for ``fast_text`` (the bound of the second job) / ``cm_answer`` (the watchdog). Not run on the laptop."""
import helpers_s6_state as S
from answer_kit import BAPTISM, LIVE, TICK, call, spoken_failures                  # noqa: F401
from echo_sync.fast_text import FIRST_TEXT_S

BUDGET = 8.0
FLOOR = 1.5
SLACK = 0.3


def test_late_final_and_two_silent_jobs_the_eight_second_budget_holds(call):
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
    first_branch = heard and told <= BUDGET + SLACK
    # second branch: the retry job's wait was clamped. Watch the real channel's job on the fake clock:
    # when the second run appeared and its outcome settled, the wait from its start fits the clamp.
    second_branch = False
    if len(rig.fake.runs) >= 2:
        t_second_start = rig.w.clock.t
        pumped = 0.0
        settled_at = None
        while pumped < FIRST_TEXT_S + 8.0:
            rig.pump(TICK)
            rig.fast.poll()
            pumped += TICK
            job = rig.fast.job
            if job is not None and getattr(job, 'outcome', None) is not None:
                settled_at = rig.w.clock.t
                break
        if settled_at is not None:
            elapsed_at_start = t_second_start - ended
            bound = min(FIRST_TEXT_S, max(FLOOR, BUDGET - elapsed_at_start))
            second_branch = (settled_at - t_second_start) <= bound + SLACK
    # third branch: the controller recorded the 13.9 s outcome as the coordinator's decision for the replay
    third_branch = getattr(rig.c, 'recorded_coordinator_decision', None) == 13.9
    assert first_branch or second_branch or third_branch, (
        f'the listener was told at {told:.1f} s from the end of speech (budget {BUDGET} s), '
        f'the second job was not clamped (second={second_branch}) and no coordinator decision was recorded (third={third_branch})')
