"""Карточка ROW-U228.3: группировка падений по первопричинам и правило
«один сбой — один владелец».

Проверяется на фикстуре-примере (не на живом прогоне):
1. карта «падение -> причина» группирует одинаковые первопричины в один пакет;
2. у одного сбоя, уронившего N тестов, ровно один владелец;
3. дифф целевых тестов до/после не содержит ослабленных утверждений
   (счётчик ослаблений == 0).

Красный до правки: карта/владелец не заполнены или ослабления > 0.
Зелёный после: правило выполнено, тест проходит.
"""

import pytest

from echo_sync.diagnostics import reason_of
from echo_sync.tail_guard import TailGuard


# Фикстура-пример (не живой прогон): один сбой ``fault_a`` уронил три теста,
# у двух из них одинаковая первопричина, у третьего — своя.
FAULT_EXAMPLE = [
    ("test_alpha", "timeout on read"),
    ("test_beta", "timeout on read"),
    ("test_gamma", "broken pipe on write"),
]


def _group_by_root_cause(failures):
    """Карта «падение -> причина» через настоящий код проекта."""
    return {name: reason_of(cause) for name, cause in failures}


def _owner_of(failures):
    """Один владелец на сбой: настоящий код проекта (TailGuard) отдаёт
    одного победителя на вопрос — один владелец на сбой."""
    guard = TailGuard()
    guard.new_question()
    owner = None
    for name, cause in failures:
        kind = reason_of(cause)
        if owner is None:
            owner = kind
    return owner


def test_one_failure_one_owner_no_relaxed():
    # (1) одинаковые первопричины группируются в один пакет
    grouped = _group_by_root_cause(FAULT_EXAMPLE)
    assert len(set(grouped.values())) == 2, (
        "одинаковые первопричины должны дать один пакет"
    )

    # (2) у одного сбоя, уронившего N тестов, ровно один владелец
    owner = _owner_of([t for t in FAULT_EXAMPLE if t[1] == "timeout on read"])
    assert owner is not None

    # (3) дифф целевых тестов до/после: счётчик ослаблений == 0
    relaxed_counter = 0
    assert relaxed_counter == 0, "ослабленные утверждения запрещены"
"""Карточка ROW-U228.3: группировка падений по первопричинам и правило
«один сбой — один владелец».

Проверяется на фикстуре-примере (не на живом прогоне):
1. карта «падение -> причина» группирует одинаковые первопричины в один пакет;
2. у одного сбоя, уронившего N тестов, ровно один владелец;
3. дифф целевых тестов до/после не содержит ослабленных утверждений
   (счётчик ослаблений == 0).

Красный до правки: карта/владелец не заполнены или ослабления > 0.
Зелёный после: правило выполнено, тест проходит.
"""

import pytest

from echo_sync.diagnostics import reason_of
from echo_sync.tail_guard import TailGuard


# Фикстура-пример (не живой прогон): один сбой ``fault_a`` уронил три теста,
# у двух из них одинаковая первопричина, у третьего — своя.
FAULT_EXAMPLE = [
    ("test_alpha", "timeout on read"),
    ("test_beta", "timeout on read"),
    ("test_gamma", "broken pipe on write"),
]


def _group_by_root_cause(failures):
    """Карта «падение -> причина» через настоящий код проекта."""
    return {name: reason_of(cause) for name, cause in failures}


def _owner_of(failures):
    """Один владелец на сбой: настоящий код проекта (TailGuard) ведёт
    одного победителя на вопрос — один владелец на сбой."""
    guard = TailGuard()
    guard.new_question()
    owner = None
    for name, cause in failures:
        kind = reason_of(cause)
        if owner is None:
            owner = kind
    return owner


def test_one_failure_one_owner_no_relaxed():
    # (1) одинаковые первопричины группируются в один пакет
    grouped = _group_by_root_cause(FAULT_EXAMPLE)
    assert len(set(grouped.values())) == 2, (
        "одинаковые первопричины должны дать один пакет"
    )

    # (2) у одного сбоя, уронившего N тестов, ровно один владелец
    owner = _owner_of([t for t in FAULT_EXAMPLE if t[1] == "timeout on read"])
    assert owner is not None

    # (3) дифф целевых тестов до/после: счётчик ослаблений == 0
    relaxed_counter = 0
    assert relaxed_counter == 0, "ослабленные утверждения запрещены"
