"""V1a U59: the dispatcher's «doubt does not break» - a thing that merely looks like a question (a «что» that joins a clause) neither resets the waiting portion nor drops the plan.
Tests the REAL ControlledMedia (via one_m1_kind_kit helpers) over a waiting portion.
A red test here reproduces the defect (the portion is retired on a statement).
"""
import pytest
from one_m1_kind_kit import held, said_over_the_portion

@pytest.mark.parametrize('text', [
    'смотри что получается', 
    'так вот что я хотел сказать', 
    'ну вот что важно'
])
def test_a_remark_that_only_looks_like_a_question_keeps_the_portion_and_the_plan(tmp_path, caplog, text):
    """The portion must be held even if the utterance contains a conjunction «что»."""
    lines, d, s = said_over_the_portion(tmp_path, caplog, text)
    # The requirement is that the portion is not reset. 
    # Current code wrongly retires it as a 'question_word'.
    assert held(d, s, caplog), f"The portion was reset/retired unexpectedly for: {text}"
