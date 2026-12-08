"""E882 (P0): a correction after an answer is told by its MEANING, not by a list of words.

Backlog row: «Поправка по смыслу, не по словам: «неправильно», «нет», «ну так», «не так» с любым ударением — по смыслу реплики после ответа, без списка слов».
Acceptance: a correction after an answer is a correction; a remark that is NOT a correction does not count as one.

Real ControlledMedia (``helpers_night_memory.Call``). The verdict is read from the ``echo-sync judge`` line.
"""
import logging
import re

import pytest

import helpers_night_memory as M

ANSWER = 'Первая часть ответа про инерцию. Вторая часть ответа про силу. Третья часть ответа про массу.'
CORRECTION = 'correction'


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


def test_a_correction_after_an_answer_is_a_correction(make, lines):
    """«неправильно» after the answer is a correction of it."""
    call = make()
    after_answer(call)
    row = lines.verdict(call.say('неправильно'))
    assert row is not None and row['kind'] == CORRECTION, f'a plain correction after the answer: {row}'


def test_a_correction_with_dispute_words_after_an_answer_is_a_correction(make, lines):
    """«нет-нет, ты сказал неправильно» — a correction that also disputes the portion — is still a correction of the answer, not a silent dispute."""
    call = make()
    after_answer(call)
    row = lines.verdict(call.say('нет-нет, ты сказал неправильно'))
    assert row is not None and row['kind'] == CORRECTION, f'a correction that disputes the portion is still a correction: {row}'


def test_a_remark_about_pace_is_not_a_correction(make, lines):
    """«не так быстро, пожалуйста» shares the words «не так» but corrects nothing: it is not a correction."""
    call = make()
    after_answer(call)
    row = lines.verdict(call.say('не так быстро, пожалуйста'))
    assert row is not None and row['kind'] != CORRECTION, f'a pace remark is not a correction: {row}'
