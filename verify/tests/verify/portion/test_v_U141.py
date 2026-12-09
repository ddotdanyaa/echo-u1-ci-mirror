import pytest
from portion_kit import call, rig_of, utter
from test_repeat_cases import ASK, P1, P2, P3

def test_portion_repeats_while_owner_writes_and_advances_on_final_word(call):
    # Setup a rig with three portions
    rig = rig_of(call)
    rig.asks('u1', ASK, 0, f'{P1} {P2} {P3}')
    assert rig.said() == [P1], f"Initial portion should be {P1}"
    
    # Simulate writing (speech that is not the final word)
    rig.pump(4.0)
    assert P1 in rig.said(), "Portion should repeat during writing"
    
    # Simulate saying the final word of the portion
    # The last word of P1 is the last word of the string P1.
    last_word = P1.split()[-1]
    utter(rig, last_word, turn='u2', final=last_word)
    rig.pump(0.5)
    
    # Assert progression to the second portion
    assert P2 in rig.said(), f"Should have moved to {P2}, but said: {rig.said()}"

def test_no_false_step_on_random_questions(call):
    rig = rig_of(call)
    rig.asks('u1', ASK, 0, f'{P1} {P2} {P3}')
    
    # Ask a question while "writing"
    question = "а как это пишется"
    utter(rig, question, turn='u2', final=question)
    rig.pump(1.0)
    
    # Verify no advancement
    assert P2 not in rig.said(), "Should not advance on a question"
