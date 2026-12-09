"""V U255: English practice mode - the command is a whole separate utterance.

Spec of the owner (ECHO_English_mode_for_Claude.txt, point 1): «Командой считается отдельная завершённая реплика пользователя, совпавшая целиком после нормализации регистра, пробелов и конечной пунктуации.
Режим хранится в состоянии текущего звонка… Новый самостоятельный звонок начинается в обычном режиме.»
Seen on claude/one 302ccead: ``cm_kind._english_practice`` looks for the words inside the utterance («'тренировка английского' in said»), so «расскажи про тренировка английского» turns the mode on, and any phrase that holds the words and «стоп» turns it off."""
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


def test_the_words_inside_another_utterance_do_not_turn_the_mode_on(call, tmp_path):
    rig = _call(call, tmp_path, mode=False)
    _say(rig, 'u1', 'расскажи про тренировка английского')
    mark = len(rig.said())
    _say(rig, 'u2', 'зарплата')
    assert 'Salary' not in _new(rig, mark), f'U255: the mode was turned on by words inside a longer utterance: {rig.said()}'


def test_the_words_inside_another_utterance_do_not_turn_the_mode_off(call, tmp_path):
    rig = _call(call, tmp_path)
    _say(rig, 'u1', 'расскажи как закончить тренировка английского завершена или стоп')
    mark = len(rig.said())
    _say(rig, 'u2', 'зарплата')
    assert 'Salary' in _new(rig, mark), f'U255: the mode was turned off by words inside a longer utterance: {rig.said()}'


@pytest.mark.parametrize('on', ['Тренировка английского.', '  ТРЕНИРОВКА   английского!  ', 'тренировка английского'])
@pytest.mark.parametrize('off', ['Тренировка английского завершена.', 'тренировка  английского  завершена!', 'ТРЕНИРОВКА АНГЛИЙСКОГО ЗАВЕРШЕНА'])
def test_the_command_is_the_whole_utterance_after_case_blanks_and_the_last_punctuation(call, tmp_path, on, off):
    rig = _call(call, tmp_path, mode=False)
    _say(rig, 'u1', on, 3.0)
    mark = len(rig.said())
    _say(rig, 'u2', 'зарплата')
    assert 'Salary' in _new(rig, mark)
    _say(rig, 'u3', off, 3.0)
    mark = len(rig.said())
    _say(rig, 'u4', 'зарплата')
    assert 'Salary' not in _new(rig, mark)


def test_a_new_call_starts_in_the_usual_mode(call, tmp_path):
    rig = _call(call, tmp_path, mode=False)
    _say(rig, 'u1', 'зарплата')
    assert 'Salary' not in rig.said()
