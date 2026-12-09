"""V U250 (backlog 3026): English practice mode — phrase lookup and honest «в банке нет» for words absent from the bank.

Acceptance: тест через ControlledMedia в режиме: «большая мечта» → «A big dream»; «как по-английски зарплата» → «Salary»; «переведи принять условия» → «Accept terms»; слово, которого нет в банке, → ответ «в банке нет» без перевода от модели.
"""
import json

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


def _feed(rig, uid, text):
    rig.w.feed(S.turn_created(uid, 'user', text.split()[0]))
    rig.w.feed(S.turn_done(uid, 'user', text))
    rig.pump(2.0)


def test_english_practice_phrase_lookup_and_honest_empty(call, tmp_path):
    bank_file = tmp_path / 'practice.json'
    bank_file.write_text(json.dumps(BANK), encoding='utf-8')

    rig = call(english_practice_file=str(bank_file))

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
    assert 'в банке нет' in new_said, f'U250: expected "в банке нет" in {new_said}'
    assert 'Salary' not in new_said and 'A big dream' not in new_said and 'Accept terms' not in new_said, \
        f'U250: unknown word must not produce a translation, got {new_said}'
