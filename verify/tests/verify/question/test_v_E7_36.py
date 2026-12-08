"""V2 E7-36: a question the provider splits keeps its head — through the real ControlledMedia (the rig ``call``).

Backlog row 1946: «f2_fix1: вопрос, разрезанный провайдером, теряет голову (R-F2)». The product fix lives in Q2 (E7-12); this is the guard: the head of a question said in one turn and the tail in the next must both reach the job, even when an old plan waits.

Real ControlledMedia, NativeMediaSocket and FastText (rig ``call``). Not run on the laptop.
"""
import pytest

import helpers_s6_state as S
from question_kit import ACCOUNT, AMORT, AMORT_ANSWER, LIVE_RULES, MATERIALS, TICK, answered, call, heard, plan      # noqa: F401 - call is the fixture

SPLIT_QUESTIONS = [
    ('Сколько стоит', 'баррель нефти'),
    ('Когда родился', 'Пушкин'),
    ('Что такое', 'налоговый вычет'),
    ('Где находится', 'Марианская впадина'),
    ('Как называется наука, которая изучает', 'грибы'),
]


@pytest.mark.parametrize('head,tail', SPLIT_QUESTIONS, ids=['cost', 'born', 'deduction', 'trench', 'fungi'])
def test_a_question_split_by_the_provider_keeps_its_head_over_a_waiting_plan(call, head, tail):
    """While an old plan waits, the provider splits a new question in two turns: the head must not be replaced by the old plan's question."""
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    rig.pump(1.0)
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.pump(0.3)
    rig.w.feed(S.turn_done('u1', 'user', head))
    rig.pump(0.5)
    rig.w.feed(S.turn_created('u2', 'user', ''))
    rig.pump(0.3)
    rig.w.feed(S.turn_done('u2', 'user', tail))
    rig.pump(TICK * 3)
    texts = [run.question for run in rig.fake.runs]
    assert texts, f'no job was asked for {head} / {tail}'
    asked = texts[-1]
    assert head in asked, f'the head was lost: {asked!r}'
    assert tail in asked, f'the tail was lost: {asked!r}'


@pytest.mark.parametrize('head,tail', SPLIT_QUESTIONS[:3], ids=['cost', 'born', 'deduction'])
def test_a_question_split_by_the_provider_keeps_its_head_and_its_answer_is_spoken(call, head, tail):
    """The job asked the whole split question must be able to answer and the answer must be spoken."""
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    rig.pump(1.0)
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.pump(0.3)
    rig.w.feed(S.turn_done('u1', 'user', head))
    rig.pump(0.5)
    rig.w.feed(S.turn_created('u2', 'user', ''))
    rig.pump(0.3)
    rig.w.feed(S.turn_done('u2', 'user', tail))
    rig.pump(TICK * 3)
    texts = [run.question for run in rig.fake.runs]
    assert texts, 'no job was asked'
    asked = texts[-1]
    assert head in asked, f'the head was lost: {asked!r}'
    answered(rig, len(rig.fake.runs) - 1, AMORT_ANSWER)
    rig.pump(3.0)
    assert heard(rig, 'перенос стоимости'), f'the job answer was not spoken: {rig.said()}'
