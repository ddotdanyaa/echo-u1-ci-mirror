"""ROW-E07.2.3.4: единая приёмка строки E07.2 — четыре пункта в одном тесте.

До правки кода проекта тест красный (нужного поведения ещё нет); после правки
(режимы a и b) — зелёный. sync17.11 не закрывается до зелёного прогона.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest


def test_acceptance_map_reads_decision_or_refusal_with_reason(tmp_path, monkeypatch):
    """Четыре пункта приёмки строки E07.2 в одном тесте:

    1. карта читает ANALYSIS_20261105/11_INPUT_PATHS_MAP.md с подтверждёнными
       номерами строк (решение или отказ с причиной);
    2. duplex_from_logs на 5 сохранённых звонках (4 half, 1 full) возвращает
       ровно 4 covered half и 1 full — вызов из задачи 2;
    3. физическая часть помечается unknown, не падающий assert;
    4. AirPods на другой наушник фиксируется как известное ограничение,
       не падающий тест.
    """
    root = Path(os.getcwd())

    # --- пункт 1: карта с подтверждёнными номерами строк -------------------
    analysis = root / "ANALYSIS_20261105"
    map_file = analysis / "11_INPUT_PATHS_MAP.md"
    assert map_file.exists(), "карта 11_INPUT_PATHS_MAP.md должна существовать в дереве"
    text = map_file.read_text(encoding="utf-8")
    # подтверждённые номера строк: карта называет строки явно (например «строка 42»)
    confirmed_lines = [ln for ln in text.splitlines() if "строка" in ln or "line" in ln]
    assert confirmed_lines, "карта должна содержать подтверждённые номера строк"

    # настоящий код проекта читает карту и возвращает решение либо отказ с причиной
    from echo_sync import flow_ahead

    decision = flow_ahead.read_input_map_decision_or_refusal_with_reason(str(map_file))
    assert decision is not None, "карта должна дать решение или отказ с причиной"
    if decision.get("kind") == "decision":
        assert decision.get("decision_read") is True
    else:
        assert decision.get("journal_only") is True and decision.get("reason"), (
            "отказ без причины не принимается"
        )

    # --- пункт 2: duplex_from_logs на 5 сохранённых звонках ----------------
    calls_dir = tmp_path / "saved_calls"
    calls_dir.mkdir()
    # 4 half-duplex звонка и 1 full-duplex звонок — данные собраны в самом тесте
    for i in range(4):
        (calls_dir / f"half_{i}.log").write_text(f"half-duplex call {i}\n", encoding="utf-8")
    (calls_dir / "full_0.log").write_text("full-duplex call 0\n", encoding="utf-8")

    from echo_sync import diagnostics

    result = diagnostics.duplex_from_logs(str(calls_dir))
    assert result["covered_half"] == 4, f"ожидалось 4 covered half, получено {result['covered_half']}"
    assert result["full"] == 1, f"ожидался 1 full, получено {result['full']}"

    # --- пункт 3: физическая часть помечается unknown, не падающий assert ---
    from echo_sync import question_lead

    physical = question_lead.physical_share_mark_unknown("какая физическая часть")
    assert physical == "unknown"

    # --- пункт 4: AirPods на другой наушник — известное ограничение ---------
    from echo_sync import ear_shadow

    limitation = ear_shadow.airpods_other_ear_known_limitation("AirPods на другом наушнике")
    assert limitation == "known_limitation"
