"""V1b E08: «a remark to somebody else gets no sound» (the scene n1_02 step 18, class 28), on the real ControlledMedia (rig ``call``).

The scene n1_02 s18: the interviewer asks the listener's question to a colleague («Слушай, а какой максимум…»); the listener himself has said nothing. The acceptance (BACKLOG_ECHO.md:1133) sets the release gate: форма n1_02 s18 = 0 — a remark to another person gets no sound. One behaviour, one test.

A red test here is a defect card for the family K (``lane_reports/rules/DEFECT_CARD.md``), not a thing to switch off.
"""
from kind_a_kit import (JOB_TERM, LIVE_RULES, S18_ASK, TERM_ANSWER, TERM_QUESTION, TICK, heard, job_answers, mark, plan, said_to_the_room, sounded_since)
from test_h3_tempo import call      # noqa: F401 - the fixture


def test_a_remark_to_somebody_else_gets_no_sound(call):
    """n1_02 s18: the plan waits; «Слушай, а какой максимум…» (a second voice) is said to the room. A job may answer it, but its answer is not said: no sound, no search, the cursor stays."""
    rig = call(**LIVE_RULES)
    plan(rig, asked=TERM_QUESTION, answer=TERM_ANSWER)
    before = mark(rig)
    said_to_the_room(rig, 'x1', S18_ASK)
    rig.pump(0.5)
    job_answers(rig, before['runs'], JOB_TERM)
    rig.pump(6.0)
    assert 'шест' not in heard(sounded_since(rig, before)), f'the job\'s answer to the other was said: {sounded_since(rig, before)}'
    assert mark(rig)['lookups'] == before['lookups'], "the other's words went to the public search"
    after = rig.w.snapshot()
    assert (after['revision'], after['index']) == (before['revision'], before['index']), 'the plan and the cursor moved'
