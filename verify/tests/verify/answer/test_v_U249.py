"""V1 U249 (backlog 3025): English practice mode — «тренировка английского» turns the mode on, a Russian word is looked up in the owner's bank and the English word is said; «тренировка английского завершена» turns the mode off and the word is no longer translated."""
import json

import pytest

import helpers_s6_state as S
from answer_kit import call

BANK = {"english": {"words": [{"en": "Salary", "ru": "Зарплата"}, {"en": "Apple", "ru": None}]}}


def _with_bank(rig, path):
    """The stand call() does not run the host: the bank goes on the controller as the host puts it (controlled_host.py, next to
    prepared_answers_file at :340-342, from the profile key english_practice_file)."""
    try:
        from echo_sync import english_practice
    except ImportError:
        pytest.fail('U249: no module echo_sync/english_practice.py with load(path) -> the bank of the English practice mode')
    rig.c.english_bank = english_practice.load(str(path))
    return rig


def _feed(rig, uid, text):
    rig.w.feed(S.turn_created(uid, 'user', text.split()[0]))
    rig.w.feed(S.turn_done(uid, 'user', text))
    rig.pump(2.0)


def test_english_practice_mode_translates_and_respects_off(call, tmp_path):
    bank_file = tmp_path / 'practice.json'
    bank_file.write_text(json.dumps(BANK), encoding='utf-8')

    rig = _with_bank(call(), bank_file)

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


def test_the_profile_key_reaches_the_host():
    from echo_sync.settings import resolve
    assert resolve({'english_practice_file': 'bank.json'}).get('english_practice_file') == 'bank.json',         'U249: english_practice_file is not a profile key (settings.DEFAULTS next to prepared_answers_file, and the path-key tuple settings.py:474)'
    import inspect
    import echo_sync.controlled_host as H
    assert 'english_practice_file' in inspect.getsource(H),         'U249: the host does not load the English bank from the profile (next to prepared_answers_file, controlled_host.py:340-342)'
