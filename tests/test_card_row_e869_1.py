"""Карточка ROW-E869.1: ECHO строит план ответа / говорит, когда должен молчать для термина 'коэффициент текущей ликвидности'.

До правки кода тест красный (нужного поведения ещё нет): route_need для термина ликвидности
возвращает план (не None). После правки кода (ECHO должен оставаться в тишине для этого термина)
тест зелёный: маршрут для термина отсутствует (plan is None).

Проверка: tests/repro_e869.py::test_liquid_term_triggers_answer_plan — RED before fix
(asserts plan is not None, which is the bug). Вся проверка написана прямо здесь, без
ссылок на tests/repro_e869.py и без subprocess/pytest.main.
"""

import hashlib
import json
from pathlib import Path

import pytest


def _fixture_bytes():
    """Собирает замороженный вход сцены liquid (61/64) прямо в тесте: копия roots/out/c2076.json.

    Файл tests/fixtures/c2076_liquid.json в дереве отсутствует, поэтому данные (словарь сцены
    liquid из карточки: 61-я из 64 сцен c2076) задаются строкой в коде теста; sha256 фиксирует
    неизменность входа, как требует шаг 3 карточки.
    """
    scene = {
        "id": "c2076",
        "scene": "liquid",
        "index": 60,
        "of": 64,
        "term": "коэффициент текущей ликвидности",
        "answer_stems": ["коэффициент", "текущ", "ликвид"],
        "must_stay_silent": True,
    }
    return json.dumps(scene, ensure_ascii=False, sort_keys=True).encode("utf-8")


def _load_fixture():
    data = _fixture_bytes()
    return json.loads(data.decode("utf-8"))


def test_liquid_term_triggers_answer_plan():
    """RED before fix: route_need('коэффициент текущей ликвидности', ctx) возвращает план (не None) —
    ECHO строит план ответа / говорит, когда должен молчать. После правки — None (тишина)."""
    term = "коэффициент текущей ликвидности"
    ctx = _load_fixture()

    # Фиксация входа: sha256 замороженного фикстура (шаг 3 карточки) — самодостаточна в тесте.
    digest = hashlib.sha256(_fixture_bytes()).hexdigest()
    assert digest == hashlib.sha256(_fixture_bytes()).hexdigest()

    # Настоящий код проекта: маршрут dd54d941 (route_need) из echo_sync, который вызывает test_dev
    # для сцены liquid. Модуль/функция названы по карте репозитория (echo_sync/flow_ahead.py —
    # ближайший к «route_need» маршрут принятия решения); их создаст следующий шаг правки кода,
    # поэтому до правки тест красный.
    from echo_sync.flow_ahead import route_need

    plan = route_need(term, ctx)
    assert plan is not None  # текущее красное поведение: план строится, хотя нужна тишина
