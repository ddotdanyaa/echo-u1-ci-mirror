"""V U260: English practice mode - the other direction: an English word or phrase of the bank gets its Russian form.

Row U260 (coordinator 09.12, P2). Owner, the ChatGPT trial before the call (ECHO_chat_export.txt): «И ещё перевод в две стороны может быть, не только с русского на английский, а с английского на русский».
Seen on claude/one 302ccead: the mode looks up Russian keys only (``english_practice.load`` keeps ``{normalized ru: en}``), so «Salary» is answered «в банке нет». The language of the utterance is told by the product's own
``lang_hint.lang_hint`` (alphabet and frequent words), not by a new detector. An English phrase that is not in the bank goes to the model like the Russian one of U259 (no «в банке нет»)."""
import json

import pytest

import helpers_s6_state as S
from answer_kit import call
from echo_sync import english_practice

BANK = {"english": {
    "words": [{"en": "Salary", "ru": "Зарплата"}, {"en": "Partnership", "ru": "Партнёрство"}, {"en": "Signature", "ru": "Подпись"}, {"en": "Law", "ru": "Закон"},
              {"en": "Accept terms", "ru": "Принять условия"}, {"en": "Job", "ru": "Работа"}],
    "sentences": [{"en": "I will work.", "ru": "Я буду работать"}],
}}


def _say(rig, uid, text, seconds=6.0):
    rig.w.feed(S.turn_created(uid, 'user', text.split()[0]))
    rig.w.feed(S.turn_done(uid, 'user', text))
    rig.pump(seconds)


def _call(call, tmp_path, mode=True):
    bank_file = tmp_path / 'practice.json'
    bank_file.write_text(json.dumps(BANK), encoding='utf-8')
    rig = call(max_auto_repeats=0)
    rig.c.english_bank = english_practice.load(str(bank_file))     # as controlled_host.py puts it from the profile key english_practice_file
    if mode:
        _say(rig, 'u0', 'тренировка английского', 3.0)
    return rig


def _new(rig, mark):
    return rig.said()[mark:]


@pytest.mark.parametrize('heard, wanted', [('Salary', 'Зарплата'), ('salary.', 'Зарплата'), ('Accept terms', 'Принять условия'), ('i will work', 'Я буду работать')])
def test_an_english_word_or_phrase_of_the_bank_gets_the_russian_form(call, tmp_path, heard, wanted):
    rig = _call(call, tmp_path)
    mark = len(rig.said())
    _say(rig, 'u1', heard)
    assert _new(rig, mark) == [wanted], f'U260: {heard!r} -> {_new(rig, mark)}'


def test_an_english_phrase_that_is_not_in_the_bank_is_not_answered_with_the_bank_miss(call, tmp_path):
    rig = _call(call, tmp_path)
    mark = len(rig.said())
    _say(rig, 'u1', 'I will send the resume tomorrow')
    assert 'в банке нет' not in _new(rig, mark), f'U260: the model was not asked: {_new(rig, mark)}'


def test_the_russian_direction_is_not_broken(call, tmp_path):
    rig = _call(call, tmp_path)
    mark = len(rig.said())
    _say(rig, 'u1', 'зарплата')
    assert _new(rig, mark) == ['Salary']


def test_outside_the_mode_an_english_word_is_not_translated(call, tmp_path):
    rig = _call(call, tmp_path, mode=False)
    _say(rig, 'u1', 'Salary')
    assert 'Зарплата' not in rig.said()
