"""V U250 (backlog 3026): English practice mode — phrase lookup and honest «в банке нет» for words absent from the bank.

Acceptance: тест через ControlledMedia в режиме: «большая мечта» → «A big dream»; «как по-английски зарплата» → «Salary»; «переведи принять условия» → «Accept terms»; слово, которого нет в банке, → ответ «в банке нет» без перевода от модели.
"""
import json

import pytest

import helpers_s6_state as S
from answer_kit import call

BANK = {
    "english": {
        "words": [
            {"en": "Salary", "ru": "Зарплата"},
            {"en": "Accept terms", "ru": "принять условия"},
        ],
        "sentences": [
            {"en": "A big dream", "ru": "большая мечта"},
        ],
    }
}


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


def test_english_practice_phrase_lookup_and_honest_empty(call, tmp_path):
    bank_file = tmp_path / 'practice.json'
    bank_file.write_text(json.dumps(BANK), encoding='utf-8')

    rig = _with_bank(call(), bank_file)

    # Turn the mode on
    _feed(rig, 'u1', 'тренировка английского')

    # A multi-word phrase found in english.sentences
    before = len(rig.said())
    _feed(rig, 'u2', 'большая мечта')
    new_said = rig.said()[before:]
    assert 'A big dream' in new_said, f'U250: expected "A big dream" in {new_said}'

    # A word with a prefix («как по-английски») still resolves to the bank entry
    before = len(rig.said())
    _feed(rig, 'u3', 'как по-английски зарплата')
    new_said = rig.said()[before:]
    assert 'Salary' in new_said, f'U250: expected "Salary" in {new_said}'

    # A phrase with a prefix («переведи») still resolves
    before = len(rig.said())
    _feed(rig, 'u4', 'переведи принять условия')
    new_said = rig.said()[before:]
    assert 'Accept terms' in new_said, f'U250: expected "Accept terms" in {new_said}'

    # A word that is NOT in the bank: honest «в банке нет», no model fabrication
    before = len(rig.said())
    _feed(rig, 'u5', 'фузз')
    new_said = rig.said()[before:]
    assert len(new_said) == 1 and 'по-английски' in new_said[0].casefold(), f'U250/U258: expected the hint «Как по-английски …?» in {new_said}'     # U258: was «в банке нет»
    assert 'Salary' not in new_said and 'A big dream' not in new_said and 'Accept terms' not in new_said, \
        f'U250: unknown word must not produce a translation, got {new_said}'
