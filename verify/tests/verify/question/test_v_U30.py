import pytest
import sys
sys.path.append('tests')
from question_kit import call, TICK
from test_h4_ear_first import speaks

@pytest.mark.parametrize('heard, expected_question', [
    ('то платит ндфл', 'Кто платит НДФЛ'),
    ('кто такое плотность', 'Что такое плотность'),
])
def test_the_ear_accepts_misheard_question_word(call, heard, expected_question):
    """The ear accepts a question even if the interrogative word is wrong, if the rest of the question matches the bank."""
    rig = call(fast_text='on', ear_release='on')
    speaks(rig, heard, speech=1.0, turn='u1', announced=0.5)
    
    # Assert that a job was prepared despite the interrogative word being wrong
    assert len(rig.fake.runs) == 1, f"U30: expected a job to be prepared for {heard!r}"
    assert rig.fake.run(0).question == expected_question, f"U30: expected question {expected_question!r}, got {rig.fake.run(0).question!r}"
