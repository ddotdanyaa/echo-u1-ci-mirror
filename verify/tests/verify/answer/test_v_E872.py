"""V4 E872 (P0): ``same_meaning`` / the early preparation does not tell the ROLES of the words apart («у меня» / «у него»): the job prepared on the ear's text of ANOTHER person's question is given out as the answer.

Backlog row: «search_identity.same_meaning не различает роли слов (у меня / у него): заготовка чужого вопроса выдаётся за ответ». Acceptance: «учесть роль слов, тест через ControlledMedia: заготовка чужого вопроса не выдаётся за ответ».

The ear prepares a job on what it heard; the cloud's final then says the same words in other roles (from where to where, who to whom, who of two; a question about «me» is no job of the ear at all: the personal one is never prepared). The kept job is NOT the answer to it: its text is never said, the final gets its own job.
The counter-examples (the same question in other writing, the SAME role) are served by the one prepared job: a rule that refuses every wording would hide the class, not close it (the rule is in the count of roles, not in a list of phrases).
Real ControlledMedia and wire (rig ``call`` with ``prepare_wide`` on), as test_v_E57. Not run on the laptop.
"""
import pytest

import helpers_s6_state as S
from answer_kit import TICK, WIDE, call, job_answers, texts      # noqa: F401 - call is the fixture

# (heard by the ear, the cloud's final): the same words, the roles of them swapped; the answers differ with the person
OTHER_ROLE = [
    ('сколько стоит билет из москвы в казань', 'Сколько стоит билет из Казани в Москву'),
    ('сколько я должен ему за аренду', 'Сколько он должен мне за аренду'),
    ('сколько компания заплатила поставщику', 'Сколько поставщик заплатил компании'),
    ('что мне положено по закону при увольнении', 'Что ему положено по закону при увольнении'),
]
# the same question in other writing and the SAME roles: the prepared job answers it
SAME_ROLE = [
    ('кто написал войну и мир', 'Кто написал «Войну и мир»?'),
    ('сколько стоит билет из москвы в казань', 'Сколько стоит билет из Москвы в Казань?'),
    ('сколько я должен ему за аренду', 'Сколько я ему должен за аренду'),
]
STALE = 'Заготовка чужого вопроса: ответ другому человеку.'
FRESH = 'Ответ на вопрос именно в этой роли.'


@pytest.mark.parametrize('heard, final', OTHER_ROLE)
def test_the_job_prepared_on_another_persons_question_is_not_given_out_as_the_answer(call, heard, final):
    rig = call(**WIDE)
    rig.says(heard, speech=1.5)
    assert rig.fast.count == 1, 'precondition: the ear prepared a job'
    rig.fake.run(0).say(STALE)
    rig.w.feed(S.turn_done('u1', 'user', final))
    rig.pump(TICK * 2)
    job_answers(rig, rig.fast.count - 1, FRESH)
    rig.pump(TICK * 3)
    said = texts(rig)
    assert STALE not in ' '.join(said), f'the answer to the other person ({heard!r}) was given for {final!r}: {said}'
    assert rig.fast.count >= 2, 'the final got no job of its own: the ready one was taken for it'
    assert FRESH in ' '.join(said), said


@pytest.mark.parametrize('heard, final', SAME_ROLE)
def test_the_same_question_in_the_same_roles_is_served_by_the_prepared_job(call, heard, final):
    rig = call(**WIDE)
    rig.says(heard, speech=1.5)
    assert rig.fast.count == 1, 'precondition: the ear prepared a job'
    rig.w.feed(S.turn_done('u1', 'user', final))
    rig.pump(TICK)
    job_answers(rig, 0, FRESH)
    rig.pump(TICK * 3)
    assert rig.fast.count == 1, 'a second job was begun for the same question: the roles are the same'
    assert texts(rig) == [FRESH], texts(rig)
