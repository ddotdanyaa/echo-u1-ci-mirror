"""V4 U94.3: a waiting portion never swallows a NEW question.
When the owner says something new, it goes to the model and gets its own answer,
the old portion does not sound over it.
"""
from portion_kit import HEAD, PORTION, call, rig_of

NEW_QUESTION = 'Что такое дельта реки?'
NEW_ANSWER = 'Дельта реки — это место, где река делится на рукава.'


def test_a_new_question_is_answered_and_not_swallowed_by_a_waiting_portion(call):
    rig = rig_of(call)
    rig.first_portion()
    rig.pump(0.5)
    # Register a new question with its answer while a portion waits
    rig.asks('u2', NEW_QUESTION, 0, NEW_ANSWER)
    rig.pump(2.0)
    said = rig.said()
    # The new question's answer must be spoken — its first portion too, not only the tail
    assert 'дельта' in ' '.join(said).lower(), f"The new question was not answered: {said}"
    # The old waiting portion must not sound over the new answer
    assert PORTION not in said, f"The old portion sounded over the new answer: {said}"
