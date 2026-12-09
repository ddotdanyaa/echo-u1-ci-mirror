"""V2 E73.1: a question with a preface that carries the essential subject («Нынешний закон о бухгалтерском учёте, какой год принятия»)
keeps that subject in the history, so a follow-up question still sees it. The follow-up's job input must contain the subject.
"""
import pytest

from question_kit import CALL_1027, TICK, answered, call, job_input, user_turn      # noqa: F401

# (the utterance, a stem of the SUBJECT the preface carries into the follow-up)
SUBJECTS = [
    ('Нынешний закон о бухгалтерском учёте, какой год принятия', 'бухгалтер'),
    ('Налоговый кодекс, какая там статья про вычеты', 'налог'),
]


@pytest.mark.parametrize('said, subject', SUBJECTS)
def test_follow_up_job_input_keeps_the_preface_subject(call, said, subject):
    rig = call(**CALL_1027)

    # First turn: the question with a preface that names the subject
    user_turn(rig, 'u1', said)
    answered(rig, 0, 'Ответ на первый вопрос.')
    rig.pump(TICK * 2)

    # Second turn: a follow-up that refers back to the subject
    user_turn(rig, 'u2', 'А кем он подписан')

    # The follow-up must reach the job
    assert rig.fake.runs[1:], f'the follow-up for {said!r} did not reach the job'

    # The job input of the follow-up must still hold the subject from the preface
    input_text = job_input(rig, 1).lower()
    assert subject in input_text, f'follow-up job input lost the preface subject {subject!r}: {input_text!r}'
