"""V5 U237: the owner's breaking technique «перебивание» (interruption) — the way he cut the answer short on the phone: a sharp «Нет, не так», «Нет, это неправильно» in the middle of a portion.
Backlog acceptance: pour the w5/w6 breakers (kind_question) through the REAL ControlledMedia and read their red. A red test here is a found defect of the family K (the judge): the objection must reach the job with the owner's exact words and the cursor must stand.

Real ControlledMedia, ShadowEar, NativeMediaSocket (rig ``call``): the plan says the first portion of the answer, the owner interrupts with a sharp objection, the job must hear the objection word for word and the cursor must not move on. Not run on the laptop.
"""
import pytest

from question_kit import ACCOUNT, LIVE_RULES, MATERIALS, call, job_text, plan, user_turn      # noqa: F401 - call is the fixture

# the owner's own sharp interruptions — the short «Нет, …» that the phone rewrites
INTERRUPTIONS = [
    'Нет, не так',
    'Нет, это неправильно',
    'Нет, это неверно',
    'Нет, не то',
]


@pytest.mark.parametrize('said', INTERRUPTIONS, ids=[str(n) for n in range(len(INTERRUPTIONS))])
def test_the_interruption_reaches_the_job_with_the_owners_exact_words_and_the_cursor_stands(call, said):
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    cursor = rig.c.state().get('chunk_index')
    rig.pump(1.0)
    user_turn(rig, 'u1', said)
    assert rig.fake.runs[1:], f'the interruption never reached the job: {said!r}'
    assert said in job_text(rig, 1) or job_text(rig, 1) in said, f'the job received {job_text(rig, 1)!r}, the owner said {said!r}'
    assert rig.c.state().get('chunk_index') == cursor, f'the cursor moved on an interruption: {cursor} -> {rig.c.state().get("chunk_index")}'
