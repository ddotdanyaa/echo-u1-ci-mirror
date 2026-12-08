"""V4 U93 (P0): reserve_budget и reserve_brief на вершине. Строка бэклога 1733: «Верность ответа запасных дорог». Приёмка: «reserve_budget и reserve_brief на вершине, тесты зелёные».

Ключи-режимы запасных дорог (reserve_text.py, brain_short.py) должны быть в таблице флагов движка первыми (``FEATURE_FLAGS``) и разрешаться профилем, как ``reserve_text`` рядом с ними: ``reserve_budget`` — вопрос идёт сначала той дороге, чья минута его держит; ``reserve_brief`` — запасной дороге шлётся короткая инструкция. На текущем коде обоих ключей нет ни в ``FEATURE_FLAGS``, ни в ``DEFAULTS`` — профиль их теряет (unknown key ignored), поведение нельзя включить. Красный тест — карточка дефекта для семьи A (answer). Не гоняется на ноутбуке."""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'portion'))

from answer_kit import call          # noqa: F401 - call is the fixture
from echo_sync import settings as ST


def test_reserve_budget_and_reserve_brief_are_at_the_top_of_the_feature_flags():
    """Acceptance: «reserve_budget и reserve_brief на вершине» — the two keys are the first entries of FEATURE_FLAGS, before any other flag."""
    flags = list(ST.FEATURE_FLAGS.keys())
    assert 'reserve_budget' in flags and 'reserve_brief' in flags, f'U93: the reserve keys are not in FEATURE_FLAGS: {flags}'
    assert flags[:2] == ['reserve_budget', 'reserve_brief'], f'U93: the reserve keys are not at the top: {flags[:5]}'


def test_reserve_budget_and_reserve_brief_are_in_defaults_and_resolve():
    """Acceptance: the keys are not lost by the profile: they are in DEFAULTS and resolve('on') carries them with the value 'on' (not ignored as unknown)."""
    assert 'reserve_budget' in ST.DEFAULTS and 'reserve_brief' in ST.DEFAULTS, 'U93: the reserve keys are not in DEFAULTS'
    resolved = ST.resolve({'reserve_budget': 'on', 'reserve_brief': 'on'})
    assert resolved['reserve_budget'] == 'on', f"U93: reserve_budget did not resolve: {resolved.get('reserve_budget')}"
    assert resolved['reserve_brief'] == 'on', f"U93: reserve_brief did not resolve: {resolved.get('reserve_brief')}"


def test_reserve_budget_and_reserve_brief_reach_the_controller(call):
    """Acceptance: the keys flow from the profile to the controller of a real call — the rig ``call`` builds a controller whose settings carry them."""
    rig = call(reserve_budget='on', reserve_brief='on')
    assert rig.c.settings.get('reserve_budget') == 'on', f"U93: the controller did not get reserve_budget: {rig.c.settings}"
    assert rig.c.settings.get('reserve_brief') == 'on', f"U93: the controller did not get reserve_brief: {rig.c.settings}"
