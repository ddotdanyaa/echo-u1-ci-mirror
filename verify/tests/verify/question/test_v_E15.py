"""V2 E15 (backlog 1139): the material of the user: the part for the question is chosen (version, long file in whole) and it is no key. Acceptance of the row: an answer from the chosen version of the
material in the live route; the coverage of a long file is named. Lock: no key ``material_pick`` in settings.DEFAULTS, the host builds the picker of the job with no condition; the picker takes the
parts of a 40 000-character material by the question, in its cap, and of two versions of the same text the one the question names. Not run on the laptop."""
from pathlib import Path

import echo_sync
from echo_sync import material_pick
from echo_sync import settings as st

V1 = 'Версия 1 (2025). Срок хранения первичных документов: пять лет. Ставка налога: шесть процентов.'
V2 = 'Версия 2 (2026). Срок хранения первичных документов: десять лет. Ставка налога: пятнадцать процентов.'


def _filler(title, n):
    return '\n\n'.join(f'{title} абзац {i}: рассказ про устройство мельницы и про то, как зерно превращается в муку на реке.' for i in range(n))


BODY = '\n\n'.join(['# Версия 1', V1, _filler('Первая часть', 120), '# Версия 2', V2, _filler('Вторая часть', 120)])


def test_the_picker_is_no_key():
    assert 'material_pick' not in st.DEFAULTS, 'the choice of the parts of the material is a rule of the host, not a switch (no behavioural key in settings.DEFAULTS)'
    assert 'material_pick' not in st.resolve({'material_pick': 'on'}), 'a profile cannot carry the key any more'


def test_the_host_builds_the_picker_of_the_job_with_no_condition():
    source = (Path(echo_sync.__file__).parent / 'controlled_host.py').read_text(encoding='utf-8')
    assert "profile_settings['material_pick']" not in source, 'the host must not read the key'
    assert 'material_pick.for_job(' in source, 'the host builds the picker of the job'


def test_a_long_material_gives_the_part_the_question_names_in_the_cap():
    assert len(BODY) > 20000
    pick = material_pick.for_job(BODY).pick('Какая ставка налога по версии 2', ())
    assert 'пятнадцать процентов' in pick.text, 'the part of the version the question names is shown'
    assert 'шесть процентов' not in pick.text, 'the other version is not mixed into the answer'
    assert len(pick.text) <= material_pick.JOB_MATERIAL_CHARS and pick.truncated and not pick.fallback
    assert pick.total == len(BODY), 'the whole length of the material is known: the coverage can be named'
