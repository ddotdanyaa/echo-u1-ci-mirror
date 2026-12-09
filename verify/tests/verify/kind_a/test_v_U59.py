"""V1a U59: the dispatcher's rule order — a command word («стоп», «слайд N») at the start of a phrase is parsed by rule
before the question-word scan, so the waiting portion is not retired as a new question.
Tests the REAL ControlledMedia (via one_m1_kind_kit helpers) over a waiting portion.
A red test here reproduces the defect: the phrase «стоп что это» is judged a question and the portion is retired.
"""
import pytest

from one_m1_kind_kit import said_over_the_portion
from test_stable_partial_ack import PORTION


def portion_kept(d, s):
    """The same portion still waits: the chunk index and text are unchanged."""
    state = d.controller.state()
    return state['chunk_index'] == 1 and state['chunks'][1] == PORTION


@pytest.mark.parametrize('text', ['стоп что это', 'слайд 3 что'])
def test_a_command_word_at_the_start_is_parsed_before_the_question_scan(tmp_path, caplog, text):
    """«стоп что это», «слайд 3 что»: the leading command word must be parsed by rule first, so the phrase is not a
    question and the waiting portion survives."""
    lines, d, s = said_over_the_portion(tmp_path, caplog, text)
    assert portion_kept(d, s), f"The portion was retired unexpectedly for: {text}"
