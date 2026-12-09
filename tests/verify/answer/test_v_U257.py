"""V U257: English practice mode - two translations of one Russian word: ask the context, shortly.

Spec (point 2): «Если одному входу соответствуют разные переводы, коротко попроси контекст.» The export of the owner's trial call: «Работа | Job или work?».
Seen on claude/one 302ccead: ``english_practice.load`` keeps the first entry (``setdefault``), so «работа» says one of «Work»/«Job» as if it were the only one."""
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


def test_a_word_with_two_translations_gets_a_short_question_about_the_context(call, tmp_path):
    rig = _call(call, tmp_path)
    mark = len(rig.said())
    _say(rig, 'u1', 'работа')
    said = _new(rig, mark)
    assert len(said) == 1 and '?' in said[0] and len(said[0].split()) <= 10, f'U257: wanted one short question about the context, got {said}'
    assert said[0].strip() not in ('Work', 'Job'), f'U257: one of two translations was said as if it were the only one: {said}'


def test_a_word_with_one_translation_is_said_at_once(call, tmp_path):
    rig = _call(call, tmp_path)
    mark = len(rig.said())
    _say(rig, 'u1', 'зарплата')
    assert _new(rig, mark) == ['Salary']
