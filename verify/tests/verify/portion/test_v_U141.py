import pytest
from portion_kit import call, rig_of, utter
from test_repeat_cases import ASK, P1, P2, P3

def test_portion_advances_on_final_word_speech(call):
    # Setup a rig with three portions
    rig = rig_of(call)
    rig.asks('u1', ASK, 0, f'{P1} {P2} {P3}')
    assert rig.said() == [P1], f"Initial portion should be {P1}"
    
    # Simulate writing (speech that is not the final word)
    rig.pump(4.0)
    assert P1 in rig.said(), "Portion should repeat during writing"
    
    # Simulate saying the final word of the portion as an utterance
    last_word = P1.split()[-1]
    utter(rig, last_word, turn='u2', final=last_word)
    rig.pump(1.0)
    
    # Assert progression to the second portion
    assert P2 in rig.said(), f"Should have moved to {P2}, but said: {rig.said()}"
