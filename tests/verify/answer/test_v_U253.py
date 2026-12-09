"""V U253: English practice mode - a pause inside a phrase does not cut the phrase.

Row U253 (coordinator 09.12, owner 09.12 13:27, OWNER_WORDS.md:35147: «Для английского проверь целую фразу, паузу, однократное произнесение»).
Seen on claude/one 302ccead (stand, bank = the live english_practice.json): the mode answers EVERY final of the cloud at once. The cloud cuts a phrase at a pause of 0.6 s or more
into two finals, so «я буду» | «студентом» gives «в банке нет» and then «I will be a student.»; «принять» | «условия» gives «Accept terms» for the first word and «в банке нет» for the second;
«задавать» | «вопросы» says «Ask questions» twice. Wanted: the answer comes after the END of the phrase, once, for the whole phrase; an unknown word still gets one answer.
"""
import json

import pytest

import helpers_s6_state as S
from answer_kit import call
from echo_sync import english_practice

BANK = {"english": {
    "words": [{"en": "Accept terms", "ru": "Принять условия"}, {"en": "Ask questions", "ru": "задавать вопросы"}, {"en": "Salary", "ru": "Зарплата"}],
    "sentences": [{"en": "I will be a student.", "ru": "Я буду студентом."}, {"en": "I will work.", "ru": "Я буду работать"}],
}}
PAUSE = 0.8        # seconds between the two finals of one phrase: well under the 1.2 s a speaker takes to find the next word


def _final(rig, uid, text, seconds):
    rig.w.feed(S.turn_created(uid, 'user', text.split()[0]))
    rig.w.feed(S.turn_done(uid, 'user', text))
    rig.pump(seconds)


def _mode(call, tmp_path):
    bank_file = tmp_path / 'practice.json'
    bank_file.write_text(json.dumps(BANK), encoding='utf-8')
    rig = call(max_auto_repeats=0)
    rig.c.english_bank = english_practice.load(str(bank_file))     # as controlled_host.py puts it from the profile key english_practice_file
    _final(rig, 'u0', 'тренировка английского', 3.0)
    return rig, len(rig.said())


@pytest.mark.parametrize('first, second, wanted', [
    ('я буду', 'студентом', 'I will be a student.'),
    ('принять', 'условия', 'Accept terms'),
    ('задавать', 'вопросы', 'Ask questions'),
])
def test_a_pause_inside_the_phrase_gives_one_answer_for_the_whole_phrase(call, tmp_path, first, second, wanted):
    rig, mark = _mode(call, tmp_path)
    _final(rig, 'u1', first, PAUSE)
    _final(rig, 'u2', second, 15.0)
    assert rig.said()[mark:] == [wanted], f'U253: the phrase {first!r} + {second!r} must be answered once, after its end, got {rig.said()[mark:]}'


def test_a_whole_phrase_is_answered_once(call, tmp_path):
    rig, mark = _mode(call, tmp_path)
    _final(rig, 'u1', 'я буду студентом', 15.0)
    assert rig.said()[mark:] == ['I will be a student.']


def test_a_word_that_is_not_in_the_bank_still_gets_exactly_one_answer(call, tmp_path):
    rig, mark = _mode(call, tmp_path)
    _final(rig, 'u1', 'фузз', 15.0)
    assert len(rig.said()[mark:]) == 1, f'U253: {rig.said()[mark:]}'      # the text of the answer is the row U258 (the hint «Как по-английски …?»), not this row

