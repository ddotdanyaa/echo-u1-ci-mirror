"""V1a U47 (the other side of the row): a question that opens with a question word and says what it asks about stays a question over a waiting portion. «Что ж, начнём.» is the narrator's link of speech; «Что же нам делать?» is a question
(the coordinator's ruling of 06 Dec on U47: the judge is the meaning of the clause the question word stands in, not a list of words; PR 324's list of «что ж / что же» was refused).

Drives the REAL ControlledMedia (``one_m1_kind_kit.said_over_the_portion``). Not run on the laptop. This guard is green on claude/one before the fix and has to stay green after it: it holds the fix of test_v_U47.py from going too far.
"""
import pytest

from one_m1_kind_kit import said_over_the_portion


@pytest.mark.parametrize('text', ['Что же нам делать?', 'что же нам делать дальше', 'а что ж нам тогда делать'])
def test_a_question_word_that_asks_about_something_is_still_a_question_over_the_portion(tmp_path, caplog, text):
    lines, d, s = said_over_the_portion(tmp_path, caplog, text)
    assert lines and 'kind=question' in lines[-1], lines
