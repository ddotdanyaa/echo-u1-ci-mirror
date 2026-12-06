"""V4 U94.1 (М1, решение 13.11): a LONG utterance of the owner whose tail is a question gets a FRESH answer to that question (not silence, not the old answer to the
earlier question, e.g. «Двадцать пять.»); a long utterance with no question in its tail gets silence. Real ControlledMedia on the wire of the K lock (helpers_w1f.Wire);
the model is not needed: the question of the tail is a sum the engine counts itself. Time is injected."""
import os
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

from helpers_w1f import Wire                                             # noqa: E402

FIRST = 'Сколько будет пятнадцать плюс десять?'
TALK = ('Знаешь, вчера мы долго обсуждали, как устроена бухгалтерия на небольшом предприятии, где один человек ведёт учёт, считает зарплату и сдаёт отчётность, '
        'и мне кажется, что в таких местах главное не сложность правил, а порядок в бумагах и аккуратность в датах, ')
TAIL_QUESTION = 'а если подумать про цифры, сколько будет шесть умножить на семь?'
TAIL_STATEMENT = 'а если подумать про цифры, то шесть умножить на семь, наверное, как-то так и получится.'


def _cues_after(tmp_path, tail, name):
    wire = Wire(tmp_path / name)
    wire.user('u1', FIRST, 0.0, 2.0)
    wire.until(8.0)
    mark = len(wire.issued)
    wire.user('u2', TALK + tail, 10.0, 22.0)
    wire.until(30.0)
    return [text for _, text in wire.issued[mark:]]


def test_a_long_talk_with_a_question_in_the_tail_gets_a_fresh_answer(tmp_path):
    first = Wire(tmp_path / 'pre')
    first.user('u1', FIRST, 0.0, 2.0)
    first.until(8.0)
    assert any('двадцать пять' in text.casefold() for _, text in first.issued), f'U94.1 precondition: the first sum was not answered: {first.issued}'
    after = _cues_after(tmp_path, TAIL_QUESTION, 'q')
    joined = ' '.join(after).casefold()
    assert 'сорок два' in joined, f'U94.1: the question of the tail got no fresh answer: {after}'
    assert 'двадцать пять' not in joined, f'U94.1: the old answer sounded again: {after}'


def test_a_long_talk_with_no_question_in_the_tail_is_silent(tmp_path):
    after = _cues_after(tmp_path, TAIL_STATEMENT, 's')
    assert not after, f'U94.1: a long talk with no question in its tail was answered: {after}'
