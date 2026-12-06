"""V4 E882 (P0): a correction is told by its MEANING, not by a list of words («неправильно», «нет», «ну так», «не так», in any form the speaker's stress and the ear's writing give it).

Backlog row: «Поправка по смыслу, не по словам: «неправильно», «нет», «ну так», «не так» с любым ударением — по смыслу реплики после ответа, без списка слов» (owner 26.11 ~09:30: «вдруг я сейчас скажу… не неправильно, а неправильно… или скажу ну так… И у меня ничего не сработает»).
Acceptance: scenes of the correction after an answer, after a quiz question and over a presentation (a dictated portion that waits); a remark that is NOT a correction does not count as one.

Real ControlledMedia (``helpers_night_memory.Call`` for the answer and the quiz, ``helpers_s6_ack.Dictation`` with the speaker of ``test_stable_partial_ack`` for the presentation). The verdict is read from the one ``echo-sync judge`` line of the final.
Both sides of the class are here: many wordings of the correction, and remarks that share its words («не так быстро», «так, понятно») but correct nothing: a word list cannot pass both. Not run on the laptop.
"""
import logging
import re

import pytest

import helpers_night_memory as M
from one_m1_kind_kit import said_over_the_portion

ANSWER = 'Первая часть ответа про инерцию. Вторая часть ответа про силу. Третья часть ответа про массу.'
CORRECTION = 'correction'

# the same act - «that is wrong» - in the forms of speech and of the ear's writing (the double negation of the owner's own example included)
CORRECTIONS = [
    'неправильно', 'Не так.', 'нет, неправильно', 'ну нет же, это не так', 'не не так, а неправильно', 'ну так это же неверно',
    'нет-нет, ты сказал неправильно', 'ну так нет, не так всё', 'неверно это', 'это совсем не так',
]
# the words of the class, said with another act: a thanks, a go-on, a remark about the pace, a wish
NOT_CORRECTIONS = [
    'понятно, спасибо', 'так, ясно, хорошо', 'ну так, давай дальше', 'не так быстро, пожалуйста', 'да, именно так',
    'нет, спасибо, мне хватит',
]


class Lines(logging.Handler):
    def __init__(self):
        super().__init__()
        self.rows = []

    def emit(self, record):
        self.rows.append(record.getMessage())

    def verdict(self, tid):
        rows = [dict(re.findall(r'(\w+)=(\S+)', r)) for r in self.rows if r.startswith('echo-sync judge ') and ('tid=%s ' % tid) in r]
        return rows[-1] if rows else None


@pytest.fixture
def lines():
    log, handler, level = logging.getLogger('echo-sync'), Lines(), logging.getLogger('echo-sync').level
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    yield handler
    log.removeHandler(handler)
    log.setLevel(level)


@pytest.fixture
def make(tmp_path):
    calls = []

    def build(mind=lambda request: ANSWER, **over):
        call = M.Call(tmp_path / f'c{len(calls)}', mind=mind, **{'fast_text': 'on', **over})
        calls.append(call)
        return call
    yield build
    for call in calls:
        call.close()


def after_answer(call):
    call.say('Что такое инерция?')
    call.pump(1.0)


def after_quiz(call):
    call.say('Какая столица Франции?')
    call.pump(1.0)


@pytest.mark.parametrize('scene', [after_answer, after_quiz], ids=['after_answer', 'after_quiz'])
@pytest.mark.parametrize('remark', CORRECTIONS)
def test_a_correction_in_any_wording_is_a_correction_after_an_answer_and_a_quiz_question(make, lines, scene, remark):
    call = make()
    scene(call)
    row = lines.verdict(call.say(remark))
    assert row is not None and row['kind'] == CORRECTION, f'{remark!r} is a correction of what was said, the judge says: {row}'


@pytest.mark.parametrize('scene', [after_answer, after_quiz], ids=['after_answer', 'after_quiz'])
@pytest.mark.parametrize('remark', NOT_CORRECTIONS)
def test_a_remark_that_corrects_nothing_is_not_counted_as_a_correction(make, lines, scene, remark):
    call = make()
    scene(call)
    row = lines.verdict(call.say(remark))
    assert row is not None and row['kind'] != CORRECTION, f'{remark!r} corrects nothing, the judge says: {row}'


@pytest.mark.parametrize('remark', CORRECTIONS[:6])
def test_a_correction_said_over_the_presentation_is_a_correction(tmp_path, caplog, remark):
    lines, d, s = said_over_the_portion(tmp_path, caplog, remark)
    assert lines and 'kind=correction' in lines[-1], f'{remark!r} said over the waiting portion of a presentation: {lines}'


@pytest.mark.parametrize('remark', NOT_CORRECTIONS[:4])
def test_a_remark_that_corrects_nothing_over_the_presentation_is_no_correction(tmp_path, caplog, remark):
    lines, d, s = said_over_the_portion(tmp_path, caplog, remark)
    assert not [line for line in lines if 'kind=correction' in line], f'{remark!r} corrects nothing: {lines}'
