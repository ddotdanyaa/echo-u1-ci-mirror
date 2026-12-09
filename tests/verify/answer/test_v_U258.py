"""V U258: English practice mode - an ordinary question goes the usual way and keeps the mode; a single unknown word gets the hint.

Spec (point 2): «Если незнакомая реплика состоит из одного слова, подскажи формулировку «Как по-английски …?». Обычный вопрос идёт по штатному маршруту и сохраняет выбранный режим.» Point 3: only the English answer is voiced.
Seen on claude/one 302ccead: every utterance of the mode is answered from the bank or with «в банке нет»; «Сколько времени?» never reaches the usual route. Replaces the assertion of test_v_U250.py about «фузз» («в банке нет»), see the card (old_tests)."""
import json

import pytest

import helpers_s6_state as S
from answer_kit import call
from echo_sync import english_practice

BANK = {"english": {
    "words": [{"en": "Salary", "ru": "Зарплата"}, {"en": "Partnership", "ru": "Партнёрство"}, {"en": "Signature", "ru": "Подпись"}, {"en": "Law", "ru": "Закон"},
              {"en": "Accept terms", "ru": "Принять условия"}, {"en": "Job", "ru": "Работа"}, {"en": "Work", "ru": "Работа"}],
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


def test_an_ordinary_question_is_not_answered_with_the_bank_miss(call, tmp_path):
    rig = _call(call, tmp_path)
    mark = len(rig.said())
    _say(rig, 'u1', 'сколько сейчас времени')
    assert 'в банке нет' not in _new(rig, mark), f'U258: the ordinary question was taken for a word of the bank: {_new(rig, mark)}'


def test_the_mode_is_kept_after_an_ordinary_question(call, tmp_path):
    rig = _call(call, tmp_path)
    _say(rig, 'u1', 'сколько сейчас времени')
    mark = len(rig.said())
    _say(rig, 'u2', 'зарплата')
    assert 'Salary' in _new(rig, mark), f'U258: the mode is gone after an ordinary question: {_new(rig, mark)}'


def test_a_single_unknown_word_gets_the_hint_how_to_ask(call, tmp_path):
    rig = _call(call, tmp_path)
    mark = len(rig.said())
    _say(rig, 'u1', 'фузз')
    said = _new(rig, mark)
    assert len(said) == 1 and 'по-английски' in said[0].casefold() and 'фузз' in said[0].casefold(), f'U258: wanted the hint «Как по-английски фузз?», got {said}'
