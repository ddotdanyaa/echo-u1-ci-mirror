"""V2 E15 (backlog 1139): the owner's material is cut into parts for the question; of two versions of the same text the job
gets the one the question names, and the coverage of a long file is known (so the block can name «N из M знаков»).
Acceptance of the row: an answer from the chosen version of the material in the live route; the coverage of a long file is named.

Drives the REAL picker the host builds for the job (``echo_sync.material_pick.for_job`` — the same function
``controlled_host`` calls when the material rule is on, ``fast_text``'s job uses the same picker). A long material holds two
versions of one text side by side; the question names version 2. The picker must return version 2's fact and must not return
version 1's fact. A red test is a defect card for ``material_pick`` (the version the question names must be the one shown,
the other must not leak into the job). One behaviour of the acceptance per test. No source text, no file paths, no settings keys.
"""
from echo_sync import material_pick

V1_FACT = 'Ставка налога: шесть процентов.'
V2_FACT = 'Ставка налога: пятнадцать процентов.'


def _long_two_version_material():
    """Two versions of the same text in one long file (well over the job's material cap), each under its own heading."""
    filler = '\n\n'.join(f'Абзац {i}: рассказ про устройство мельницы и про то, как зерно превращается в муку на реке.' for i in range(140))
    return f'# Версия 1 (2025)\n\n{V1_FACT}\n\n{filler}\n\n# Версия 2 (2026)\n\n{V2_FACT}\n\n{filler}'


def test_the_job_picker_returns_the_version_the_question_names():
    """Acceptance: «ответ из выбранной версии материала в живом маршруте» — the question names version 2, so the material the
    job's picker returns must carry version 2's fact and must not carry version 1's fact (the other version must not leak)."""
    body = _long_two_version_material()
    assert len(body) > 20000, 'precondition: the material is long, so the job gets picked parts, not the whole file'
    pick = material_pick.for_job(body).pick('Какая ставка налога по версии 2', ())
    assert V2_FACT in pick.text, 'the version the question names must be shown to the job'
    assert V1_FACT not in pick.text, 'the other version of the same text must not leak into the job material'
    assert not pick.fallback, 'the picker must pick parts for the question, not fall back to the first characters'


def test_the_coverage_of_a_long_material_is_known():
    """Acceptance: «охват длинного файла назван» — the pick of a long material knows the whole length of the file (``pick.total``
    equals the body length), so the material block can name «N из M знаков»; the pick is truncated (the whole file does not fit)."""
    body = _long_two_version_material()
    pick = material_pick.for_job(body).pick('Какая ставка налога по версии 2', ())
    assert pick.total == len(body), 'the whole length of the long file is known: the coverage can be named'
    assert pick.truncated, 'a long file does not fit in the cap: the pick is truncated, the coverage is not the whole file'
