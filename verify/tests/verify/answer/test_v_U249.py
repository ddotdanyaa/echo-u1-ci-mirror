"""V1 U249 (backlog 3025): English practice mode — «тренировка английского» turns the mode on, a Russian word is looked up in the owner's bank and the English word is said; «тренировка английского завершена» turns the mode off and the word is no longer translated."""
import json

import helpers_s6_state as S
from answer_kit import call

BANK = {"english": {"words": [{"en": "Salary", "ru": "Зарплата"}, {"en": "Apple", "ru": None}]}}


def _feed(rig, uid, text):
    rig.w.feed(S.turn_created(uid, 'user', text.split()[0]))
    rig.w.feed(S.turn_done(uid, 'user', text))
    rig.pump(2.0)


def test_english_practice_mode_translates_and_respects_off(call, tmp_path):
    bank_file = tmp_path / 'practice.json'
    bank_file.write_text(json.dumps(BANK), encoding='utf-8')

    rig = call(english_practice_file=str(bank_file))

    # Turn the mode on
    _feed(rig, 'u1', 'тренировка английского')

    # Ask a word that is in the bank
    before = len(rig.said())
    _feed(rig, 'u2', 'зарплата')
    new_said = rig.said()[before:]
    assert 'Salary' in new_said, f'U249: expected "Salary" in {new_said}'

    # A word whose ru is None must not be translated
    before = len(rig.said())
    _feed(rig, 'u3', 'яблоко')
    new_said = rig.said()[before:]
    assert 'Apple' not in new_said, f'U249: "Apple" must not be said for a ru:null entry, got {new_said}'

    # Turn the mode off
    _feed(rig, 'u4', 'тренировка английского завершена')

    # The word must no longer be translated
    before = len(rig.said())
    _feed(rig, 'u5', 'зарплата')
    new_said = rig.said()[before:]
    assert 'Salary' not in new_said, f'U249: "Salary" must not be said outside the mode, got {new_said}'
