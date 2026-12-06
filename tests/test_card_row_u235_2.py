"""Карточка ROW-U235.2: схема записи часового тика и интеграция с КАРТА_ПРОБЛЕМ (журнал ошибок).

Красный до правки: модуля ``echo_sync.tick_record`` и валидатора схемы ещё нет
(``ImportError``/``AttributeError`` при прогоне). Зелёный после правки: запись тика
валидируется по схеме и содержит либо непустой ``repeated_classes``, либо явное
«повторов нет» с непустым ``checked_classes`` (перечень проверенных классов).

Поведение проверяется через настоящий код проекта (``echo_sync.textutil.norm_words``
для разбора текста плана на классы), а не через заглушку собственного изготовления.
"""
import json

import pytest

from echo_sync.textutil import norm_words


def _classes_from_plan(plan_text):
    """Классы, упомянутые в тексте плана тика, через настоящий textutil проекта."""
    return [word for word in norm_words(plan_text or "") if word]


def test_tick_record_schema_empty_repeats(tmp_path):
    """Пустые повторы -> явное «повторов нет» с непустым checked_classes."""
    from echo_sync import tick_record

    plan = "часовой тик: продвинул разбор R37, новых повторов класса не найдено"
    record = {
        "timestamp": "2026-12-06T10:00:00Z",
        "chat_id": "u235-row",
        "hour_progress": plan,
        "efficiency_note": "темп ровный",
        "repeated_classes": [],
        "speedup_proposal": "нет",
        "checked_classes": _classes_from_plan(plan),
    }
    path = tmp_path / "tick_record.json"
    tick_record.write_tick(record, path)
    assert path.exists()
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert tick_record.validate_tick(loaded) is True
    assert loaded["repeated_classes"] == []
    assert isinstance(loaded["checked_classes"], list) and len(loaded["checked_classes"]) > 0


def test_tick_record_schema_found_repeat(tmp_path):
    """Найденный повтор класса из КАРТА_ПРОБЛЕМ, включая слегка изменённую старую ошибку."""
    from echo_sync import tick_record

    plan = "сбой повтора R38: таймаут ожидания ответа, слегка изменённая старая ошибка R38"
    record = {
        "timestamp": "2026-12-06T11:00:00Z",
        "chat_id": "u235-row",
        "hour_progress": plan,
        "efficiency_note": "повтор класса R38",
        "repeated_classes": ["R38"],
        "speedup_proposal": "экономнее",
        "checked_classes": _classes_from_plan(plan),
    }
    path = tmp_path / "tick_record.json"
    tick_record.write_tick(record, path)
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert tick_record.validate_tick(loaded) is True
    assert isinstance(loaded["repeated_classes"], list) and len(loaded["repeated_classes"]) > 0
    assert "R38" in loaded["repeated_classes"]
    assert loaded["speedup_proposal"] in ("быстрее", "больше агентов", "экономнее", "нет")


def test_tick_record_schema_rejects_missing_checked_classes(tmp_path):
    """Схема отвергает запись без checked_classes, когда повторов нет (нет «повторов нет»)."""
    from echo_sync import tick_record

    record = {
        "timestamp": "2026-12-06T12:00:00Z",
        "chat_id": "u235-row",
        "hour_progress": "часовой тик без перечня проверенных классов",
        "efficiency_note": "нет",
        "repeated_classes": [],
        "speedup_proposal": "нет",
    }
    path = tmp_path / "tick_record.json"
    tick_record.write_tick(record, path)
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert tick_record.validate_tick(loaded) is False
