"""ROW-U235.2: часовой тик — схема записи и интеграция с КАРТА_ПРОБЛЕМ (журнал ошибок)."""
import json
from pathlib import Path

SPEEDUP_PROPOSALS = ("быстрее", "больше агентов", "экономнее", "нет")

REQUIRED = ("timestamp", "chat_id", "hour_progress", "efficiency_note",
           "repeated_classes", "speedup_proposal", "checked_classes")


def validate_tick(record):
    """Схема записи тика: обязательные поля; при пустых повторах — непустой checked_classes."""
    if not isinstance(record, dict):
        return False
    for key in REQUIRED:
        if key not in record:
            return False
    if not isinstance(record["repeated_classes"], list):
        return False
    if record["speedup_proposal"] not in SPEEDUP_PROPOSALS:
        return False
    if not record["repeated_classes"]:
        checked = record["checked_classes"]
        if not isinstance(checked, list) or not checked:
            return False
    return True


def write_tick(record, path):
    """Записать тик в ``path`` (JSON)."""
    path = Path(path)
    path.write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
