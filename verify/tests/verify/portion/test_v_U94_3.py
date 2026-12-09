"""V4 U94.3: a waiting portion never swallows a NEW question.
When the owner says something new, it goes to the model and gets its own answer,
the old portion does not sound over it.
"""
import pytest
from portion_kit import call, rig_of, utter

# Define the scenario
PORTION_TEXT = 'Солнечное затмение — это когда Луна закрывает Солнце.'
NEW_QUESTION = 'Что такое дельта реки?'
NEW_ANSWER = 'Дельта реки — это место, где река делится на рукава.'

def test_a_new_question_is_answered_and_not_swallowed_by_a_waiting_portion(call):
    # Setup the rig with a waiting portion
    rig = rig_of(call)
    rig.first_portion() # Assuming this puts a portion in the queue
    rig.pump(0.5)
    
    # Send a new question while it's waiting
    # Using 'u2' as the turn for the new user utterance
    utter(rig, NEW_QUESTION, turn='u2', final=NEW_QUESTION)
    rig.pump(2.0)
    
    # Assert that the new question was processed and the new answer is spoken
    # This should be the RED part if the current code doesn't support this
    assert NEW_ANSWER in rig.said(), f"The new question was not answered: {rig.said()}"
    assert PORTION_TEXT not in rig.said()[1:], f"The old portion sounded over the new answer: {rig.said()}"
