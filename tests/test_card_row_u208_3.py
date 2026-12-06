"""ROW-U208.3: пробный тик на малом коде выдаёт >=1 находку каждой стороны одним пакетом в бэклог/очередь,
а журнал решений привязывает каждую находку к её роли-источнику (up_1 | up_2 | down).

До правки кода красный: пробный тик возвращает 0 находок одной из сторон, либо находки пишутся
по одной за тик, либо журнал решений не содержит пары (находка, роль). После правки зелёный.
"""
import json
from pathlib import Path

import pytest

# Тик живёт в модуле проекта, ближайшем по карте репозитория к «пробному тику» карточки:
# echo_sync/flow_ahead.py. Роли и пакет находок — новая функция ``partial_tick_batch_findings``
# и отчёт ``partial_tick_report`` в этом модуле; их создаст следующий шаг правки кода,
# поэтому до правки тест красный (функций нет / поведения ещё нет).
from echo_sync import flow_ahead

ROLES = ["up_1", "up_2", "down"]


@pytest.fixture
def small_code(tmp_path):
    code = tmp_path / "small_code.py"
    code.write_text(
        "def add(a, b):\n    return a + b\n"
        "def sub(a, b):\n    return a - b\n"
        "def mul(a, b):\n    return a * b\n",
        encoding="utf-8",
    )
    return str(code)


def test_partial_tick_batch_findings(small_code, tmp_path):
    backlog = tmp_path / "BACKLOG_ECHO"
    queue = tmp_path / "queue"
    decision_log = tmp_path / "decision_log.jsonl"

    findings = flow_ahead.partial_tick_batch_findings(
        small_code,
        roles=ROLES,
        backlog=backlog,
        queue=queue,
        decision_log=decision_log,
        max_per_pass=100,
    )

    # 1) Пробный тик — частичный прогон (не полные 8 минут): он завершается и возвращает находки.
    assert isinstance(findings, list)

    # 2) Находки собраны залпом одним пакетом (<=100 за проход), а не по одной за тик.
    assert 0 < len(findings) <= 100

    by_role = {}
    for f in findings:
        by_role.setdefault(f["role"], []).append(f["id"])

    # 3) Условие приёмки: >=1 находка от повышателей (up_1, up_2) и >=1 от понижателя (down).
    assert len(by_role.get("up_1", [])) + len(by_role.get("up_2", [])) >= 1
    assert len(by_role.get("down", [])) >= 1

    # 4) Пакет выдан в бэклог/очередь одним залпом (файлы пакета существуют и непусты).
    assert backlog.exists() and backlog.stat().st_size > 0
    assert queue.exists() and queue.stat().st_size > 0

    # 5) Журнал решений: для каждой находки записана пара (находка, роль-источник).
    assert decision_log.exists()
    logged = {}
    for line in decision_log.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        entry = json.loads(line)
        logged[entry["finding_id"]] = entry["role"]
    for f in findings:
        assert f["id"] in logged, f"находка {f['id']} без записи в журнале решений"
        assert logged[f["id"]] == f["role"], (
            f"роль находки {f['id']} в журнале {logged[f['id']]} != источник {f['role']}"
        )

    # 6) Отчёт агента фиксирует «настроена, на малом коде сработала».
    report = flow_ahead.partial_tick_report(small_code)
    assert "настроена" in report and "на малом коде сработала" in report
