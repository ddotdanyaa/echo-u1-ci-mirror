"""Карточка ROW-W14.1.2: перечень агентов на серверах с временем в срезе.

Проверка (до правки кода — красный: файла среза нет или он без времени/перечня;
после правки — зелёный): срез ``cloud_context/agents_snapshot_<timestamp>.md``
(или ``.json``) существует, содержит метку времени ISO 8601, перечень агентов
(6 разовых ECHO от 16:53, старт 16:58–16:59; 7 LifeOS от 08.08 с пометкой
«не трогаем»; статусы планировщиков u1-echo-day-resume/u1-echo-night-resume/
lecture-v5-nudge/hwlab-hourly/mvp2-nudge), перечень источников
(RemoteTrigger list, list_runs, list_scheduled_tasks, list_sessions, gh api 17:15)
и ссылки владельца ⟦OWNER_WORDS.md:N⟧ как есть в тексте.
"""

import json
import re
from pathlib import Path

CLOUD_CONTEXT = Path("cloud_context")
SNAPSHOT_GLOB = "agents_snapshot_*"

# Источники, которые обязан перечислить срез (псевдокод карточки).
SOURCES = [
    "RemoteTrigger list",
    "list_runs",
    "list_scheduled_tasks",
    "list_sessions",
    "gh api",
]

# Планировщики и их ожидаемый статус в срезе.
SCHEDULERS = {
    "u1-echo-day-resume": "мёртвый",
    "u1-echo-night-resume": "мёртвый",
    "lecture-v5-nudge": "ежечасный LifeOS",
    "hwlab-hourly": "выключен",
    "mvp2-nudge": "выключен",
}


def _snapshot_files():
    return sorted(CLOUD_CONTEXT.glob(SNAPSHOT_GLOB))


def _read_snapshot(path):
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return json.loads(text)
    return text


def test_snapshot_has_timestamp_and_agent_list():
    """Срез существует, несёт ISO-8601 время и перечень агентов с источниками."""
    files = _snapshot_files()
    assert files, (
        "срез cloud_context/agents_snapshot_<timestamp> отсутствует — "
        "scripts/snapshot_agents.sh ещё не отработал"
    )
    # Берём самый свежий срез по имени (в имени — timestamp).
    snap_path = files[-1]
    data = _read_snapshot(snap_path)

    if isinstance(data, dict):
        # JSON-срез: поле времени ISO 8601.
        ts = data.get("time") or data.get("timestamp") or data.get("at_utc")
        assert ts, "в JSON-срезе нет поля времени (time/timestamp/at_utc)"
        assert re.match(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", ts
        ), f"время среза не ISO 8601: {ts!r}"
        agents = data.get("agents") or data.get("list") or []
        assert isinstance(agents, list) and agents, (
            "в JSON-срезе нет перечня агентов (agents/list)"
        )
        text = json.dumps(data, ensure_ascii=False)
    else:
        # Текстовый .md-срез: строка времени ISO 8601 и перечень.
        text = data
        assert re.search(
            r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", text
        ), "в текстовом срезе нет метки времени ISO 8601"
        assert re.search(r"агент", text, re.IGNORECASE), (
            "в текстовом срезе нет перечня агентов"
        )

    # 6 разовых ECHO от 16:53 (старт 16:58–16:59) — упоминание ECHO-сессий.
    assert "ECHO" in text, "в срезе нет упоминания ECHO-агентов"
    # 7 LifeOS от 08.08 с пометкой «не трогаем».
    assert "LifeOS" in text, "в срезе нет перечня LifeOS routines"
    assert "не трогаем" in text, (
        "в срезе нет пометки «не трогаем» для 7 LifeOS routines"
    )
    # Статусы планировщиков (мёртвые/выключены/ежечасный LifeOS).
    for name in SCHEDULERS:
        assert name in text, f"в срезе нет планировщика {name}"
    assert "мёртвый" in text or "мёртвые" in text, (
        "в срезе нет статуса мёртвых планировщиков u1-echo-*"
    )
    assert "выключен" in text or "выключены" in text, (
        "в срезе нет статуса выключенных планировщиков hwlab-hourly/mvp2-nudge"
    )
    # Источники перечислены.
    for src in SOURCES:
        assert src in text, f"в срезе не перечислен источник {src!r}"
    # Ссылки владельца ⟦OWNER_WORDS.md:N⟧ как есть в тексте среза.
    assert re.search(r"⟦OWNER_WORDS\.md:\d+⟧", text), (
        "в срезе нет ссылок владельца ⟦OWNER_WORDS.md:N⟧ как есть"
    )
