"""Карточка ROW-U228.2: приёмочный тест строки U228 (состояние пакетов и SHA).

Проверяет машиночитаемую фиксацию состояния sync17.11: внесённые пакеты по
первопричинам с их SHA, отсутствие ослабленных тестов (0) и флаг ожидания
облачного прогона. Красный до записи артефакта, зелёный после.
"""

import json
import os

import pytest


def _state_path():
    """Путь к артефакту состояния строки U228 (JSON), если он уже записан."""
    here = os.path.dirname(os.path.abspath(__file__))
    root = os.path.dirname(here)
    candidate = os.path.join(root, "artifacts", "u228_sync17_11_state.json")
    if os.path.exists(candidate):
        return candidate
    return None


def _load_state():
    path = _state_path()
    if path is None:
        return None
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def test_sync17_11_state():
    """Состояние sync17.11 зафиксировано машиночитаемо: пакеты, SHA, 0 ослабленных, ожидание облака."""
    state = _load_state()
    assert state is not None, (
        "состояние sync17.11 не зафиксировано машиночитаемо: артефакт "
        "artifacts/u228_sync17_11_state.json отсутствует"
    )

    # (1) пакеты по первопричинам с указанными SHA.
    expected = {
        "ENV": ["980c85a0"],
        "SYNTH": ["45fb7cda", "a0a24bb5"],
        "FAKES": ["015da78c", "610d0873"],
        "REDD": ["f04710f5"],
        "REDC": ["ab99f2de"],
        "KEYS": ["ab99f2de"],
    }
    packages = state.get("packages", {})
    assert isinstance(packages, dict), "таблица состояния пакетов не является словарём"
    for name, shas in expected.items():
        assert name in packages, f"пакет {name} не внесён в таблицу состояния"
        got = packages[name]
        if isinstance(got, str):
            got = [got]
        for sha in shas:
            assert sha in got, f"пакет {name}: SHA {sha} не зафиксирован (есть {got})"

    # (2) дифф тестов: 0 ослабленных тестов (проверка независимым агентом зафиксирована).
    weakened = state.get("weakened_tests")
    assert weakened is not None, "число ослабленных тестов не зафиксировано в состоянии"
    assert weakened == 0, f"ослабленных тестов должно быть 0, зафиксировано {weakened}"

    # (3) флаг «внесено, ждёт облачного прогона» установлен.
    flag = state.get("awaiting_cloud_run")
    assert flag is True, (
        "флаг «внесено, ждёт облачного прогона» не установлен в состоянии"
    )
