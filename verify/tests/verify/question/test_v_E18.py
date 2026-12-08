"""V2 E18: a clarification, an objection, an example, a context («почему?», «пример», «да/нет» without «?», a mistaken objection) beside an answer in play.
Acceptance of the backlog row: such a remark reaches the job with what was REALLY said (why / example / objection), and the partial progress of the plan is not lost when the remark is answered.

Real ControlledMedia (rig ``call``). Not run on the laptop.
"""
import pytest

from echo_sync.engine import UNASKED
from question_kit import ACCOUNT, LIVE_RULES, MATERIALS, answered, call, entry_of, job_text, plan, user_turn      # noqa: F401 - call is the fixture

SIDE_ANSWER = 'Потому что так учитывается стоимость материалов.'


def test_an_example_beside_the_answer_reaches_the_job_with_what_was_really_said(call):
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    rig.pump(1.0)
    user_turn(rig, 'u1', 'Приведите пример')
    assert rig.fake.runs[1:], 'the job never heard the example'
    assert 'пример' in job_text(rig, 1), f'the job got {job_text(rig, 1)!r}, not the example that was said'


def test_a_why_beside_the_answer_reaches_the_job_with_what_was_really_said(call):
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    rig.pump(1.0)
    user_turn(rig, 'u1', 'А почему именно так')
    assert rig.fake.runs[1:], 'the job never heard the why'
    assert 'почему' in job_text(rig, 1).lower(), f'the job got {job_text(rig, 1)!r}, not the why that was said'


def test_an_objection_beside_the_answer_reaches_the_job_with_what_was_really_said(call):
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    rig.pump(1.0)
    user_turn(rig, 'u1', 'Нет, я не согласен, это неправильно')
    assert rig.fake.runs[1:], 'the job never heard the objection'
    assert 'неправильно' in job_text(rig, 1), f'the job got {job_text(rig, 1)!r}, not the objection that was said'


def test_partial_progress_is_not_lost_when_a_remark_is_answered(call):
    """The plan's entry is neither 'revised' nor 'unasked' away by an answer to a remark beside the answer in play."""
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    rig.pump(1.0)
    user_turn(rig, 'u1', 'Нет, я не согласен, это неправильно')
    answered(rig, 1, SIDE_ANSWER)
    rig.pump(2.0)
    entry = entry_of(rig, 'материалов')
    assert entry is not None and entry.get('status') not in ('revised', UNASKED), f'partial progress lost: {entry}'
