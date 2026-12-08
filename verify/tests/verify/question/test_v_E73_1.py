"""V2 E73.1: verify that question_part preserves the essential subject from the preface in the history, 
ensuring follow-up questions maintain context. The subject must be in the history entry for the follow-up to see it.
"""
import pytest
from echo_sync.classifier import question_part
from question_kit import CALL_1027, SAID_15, TICK, answered, call, entry_of, job_input, user_turn      # noqa: F401

# (the utterance, a stem of the SUBJECT that the history must keep)
SUBJECTS = [
    ('Нынешний закон о бухгалтерском учёте, какой год принятия', 'бухгалтер'),
    ('Налоговый кодекс, какая там статья про вычеты', 'налогов'),
]

# (the utterance, a stem of an ASIDE that must NOT be in the history's topic)
ASIDES = [
    (SAID_15, 'третья минута'),
    ('Так, секунду, я сейчас микрофон поправлю, что такое амортизация', 'микрофон'),
]

@pytest.mark.parametrize('said, subject', SUBJECTS)
def test_history_preserves_subject_in_question_part_for_follow_up(call, said, subject):
    rig = call(**CALL_1027)
    user_turn(rig, 'u1', said)
    
    # The history entry must hold the subject to ensure follow-up context
    entry = entry_of(rig, subject)
    assert entry is not None, f"History entry for {said!r} lost the subject {subject!r}"
    
    answered(rig, 0, 'Ответ на первый вопрос.')
    rig.pump(TICK * 2)
    
    # Follow-up turn
    user_turn(rig, 'u2', 'А кем он подписан')
    assert rig.fake.runs[1:], 'the follow-up reached the job'
    # The job should receive the context (subject) from the previous turn in the history
    assert subject in job_input(rig, 1).lower(), f"Follow-up input lost context: {subject!r} not in {job_input(rig, 1)!r}"

@pytest.mark.parametrize('said, aside', ASIDES)
def test_history_does_not_keep_aside_in_question_part(call, said, aside):
    rig = call(**CALL_1027)
    user_turn(rig, 'u1', said)
    
    # The aside (e.g. "микрофон") should not be preserved as part of the question subject
    entry = entry_of(rig, '')
    if entry:
        assert aside not in str(entry.get('question', '')).lower(), f"History entry for {said!r} incorrectly kept aside {aside!r}"
