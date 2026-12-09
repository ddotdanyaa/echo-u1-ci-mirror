"""V U259: English practice mode - «Как по-английски …?» that is not in the bank is translated by the model.

Spec (point 2): «Для запроса «Как по-английски …?» сначала ищи в банке. Если пары нет, переведи саму фразу через уже подключённую модель с явным языком ответа.» Point 3: the answer of a translation that comes late, after the mode was ended, is skipped (the usual cancel of the voice).
End-to-end of the spec: on → «зарплата» → «Сколько времени?» → «Как по-английски: я отправлю резюме завтра?» → end while the model is still answering → an ordinary question.
Seen on claude/one 302ccead: the phrase gets «в банке нет», the model is never asked."""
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


def test_a_phrase_that_is_not_in_the_bank_is_not_answered_with_the_bank_miss(call, tmp_path):
    rig = _call(call, tmp_path)
    mark = len(rig.said())
    _say(rig, 'u1', 'как по-английски я отправлю резюме завтра')
    assert 'в банке нет' not in _new(rig, mark), f'U259: the model was not asked for the translation: {_new(rig, mark)}'

