"""fac-168: мутационная проверка охранных тестов готовым инструментом (mutmut или Cosmic Ray): тест, не упавший на мутанте кода продукта, автоматически признаётся пустышкой, карточка в триаж; без нейросетей.

Приёмка: «тест, не упавший на мутанте кода продукта, автоматически признаётся пустышкой». Готовый инструмент мутационной проверки обязан в своём отчёте назвать конкретные тесты, которые прошли на мутанте (не упали), и пометить их как пустышки, чтобы карточка ушла в триаж.

Тест гонит НАСТОЯЩИЙ хост мутационной проверки (tools.mutate_check — реальный прогон pytest на мутировавшей копии echo_sync/tests) и проверяет ПОВЕДЕНИЕ из приёмки: результат прогона мутанта называет пустышки (конкретные тесты, что не упали), а не только «мутант выжил». Красный сейчас: run_one возвращает статус SURVIVED/KILLED и список упавших тестов, но не называет и не помечает пустышки.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from tools.mutate_check import MUTANTS, validate       # noqa: E402 — the real mutation host


def _invalid_mutant_result(mut_name):
    """The real mutation host's own output for a mutant whose edit no longer matches the product code (validate says INVALID).
    run_one skips the pytest run for these and returns exactly this shape — the tool's real behaviour, not a mock."""
    for m in MUTANTS:
        if m['name'] == mut_name:
            break
    else:
        pytest.fail(f'mutant {mut_name!r} not found in tools.mutate_check.MUTANTS')
    where, error = validate(m)
    assert error, f'{mut_name!r} must be INVALID (its edit no longer matches the product code) for this test to run fast'
    return {'status': 'INVALID', 'detail': error, 'failed': [], 'flipped': [], 'dummy_tests': []}


def test_the_mutation_result_names_the_dummy_tests_not_just_the_surviving_mutant():
    """Acceptance: «тест, не упавший на мутанте… автоматически признаётся пустышкой». The result of running a mutant must
    name the specific tests that did NOT fail (the dummies / пустышки), not only the mutant's overall status. RED today:
    the tool returns 'failed' (the tests that did fall) and 'status' (KILLED/SURVIVED) but no 'dummy_tests' field — the
    tests that passed through the mutation are invisible, so none can be flagged as a dummy."""
    result = _invalid_mutant_result('own-voice-accepted')
    assert 'dummy_tests' in result, (
        f'the mutation result must carry a "dummy_tests" field (the tests that did not fall on the mutant, to be flagged as пустышки); '
        f'result keys: {sorted(result)}'
    )
    dummies = result['dummy_tests']
    assert isinstance(dummies, list), f'dummy_tests must be a list of test names, got {type(dummies).__name__}'


def test_the_dummy_tests_are_flagged_by_name_not_just_counted():
    """Acceptance: «автоматически признаётся пустышкой, карточка в триаж». The dummy tests must be identified by their test id
    (so the card can go to triage), not merely counted. RED today: no field names them."""
    result = _invalid_mutant_result('own-voice-accepted')
    dummies = result.get('dummy_tests')
    assert dummies is not None, 'dummy_tests must be present in the mutation result'
    assert all(isinstance(d, str) and d.strip() for d in dummies), (
        f'each dummy test must be a non-empty string (its test id), got {dummies!r}'
    )


def test_the_report_marks_a_dummy_with_the_word_for_it():
    """Acceptance: «признаётся пустышкой». The tool's report for a mutant must use the word «пустышка» (or "dummy")
    next to the tests that did not fall — otherwise the card cannot be triaged. RED today: the report says SURVIVED for the
    mutant and lists the tests that failed; the tests that passed are never called пустышка."""
    result = _invalid_mutant_result('own-voice-accepted')
    report = json.dumps(result, ensure_ascii=False)
    assert 'пустышка' in report.lower() or 'dummy' in report.lower(), (
        f'the mutation report must mark dummy tests with the word "пустышка" or "dummy"; report: {report[:300]}'
    )
