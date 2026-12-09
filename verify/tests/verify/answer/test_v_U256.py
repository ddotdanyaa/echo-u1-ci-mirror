"""V U256: English practice mode - the phrase of the speaker is cleaned of the words around it.

Real calls (ECHO_chat_export.txt, the owner's rehearsal with the teacher's dictation, 09.12 10:51): «Так, партнерство на английском, но...», «Подпись на английском это», «Закон на английском это», «Так, как же будет подпись».
Spec (point 2): the Russian word or phrase is looked up by exact match; «Как по-английски …?» is looked up first. Seen on claude/one 302ccead: ``english_practice.normalize`` knows four prefixes only, so every phrase with a filler word («так», «ну», «а») or the tail «на английском (это)» gets «в банке нет»."""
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


@pytest.mark.parametrize('heard, wanted', [
    ('так, партнерство на английском', 'Partnership'), ('Партнёрство на английском, но', 'Partnership'), ('подпись на английском это', 'Signature'),
    ('закон на английском', 'Law'), ('ну как будет подпись', 'Signature'), ('так, как же будет подпись', 'Signature'), ('а, переведи закон', 'Law'),
    ('как по-английски принять условия', 'Accept terms'), ('как по-английски: зарплата?', 'Salary'), ('Так, ну зарплата', 'Salary'),
])
def test_a_filler_word_and_the_tail_on_english_do_not_hide_the_bank_entry(call, tmp_path, heard, wanted):
    rig = _call(call, tmp_path)
    mark = len(rig.said())
    _say(rig, 'u1', heard)
    assert _new(rig, mark) == [wanted], f'U256: {heard!r} -> {_new(rig, mark)}'
