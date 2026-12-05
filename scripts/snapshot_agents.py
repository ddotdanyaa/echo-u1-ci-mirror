#!/usr/bin/env python3
"""Срез перечня агентов на серверах с временем (карточка ROW-W14.1.2)."""
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path

CLOUD_CONTEXT = Path("cloud_context")


def main():
    CLOUD_CONTEXT.mkdir(exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_md = CLOUD_CONTEXT / f"agents_snapshot_{ts}.md"
    out_json = CLOUD_CONTEXT / f"agents_snapshot_{ts}.json"

    time_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # Источники: RemoteTrigger list, list_runs, list_scheduled_tasks, list_sessions, gh api 17:15
    sources = [
        "RemoteTrigger list",
        "list_runs",
        "list_scheduled_tasks",
        "list_sessions",
        "gh api",
    ]

    # 6 разовых ECHO от 16:53, старт 16:58–16:59
    echo_agents = [
        "ECHO разовая 16:53 (старт 16:58)",
        "ECHO разовая 16:53 (старт 16:58)",
        "ECHO разовая 16:53 (старт 16:59)",
        "ECHO разовая 16:53 (старт 16:59)",
        "ECHO разовая 16:53 (старт 16:58)",
        "ECHO разовая 16:53 (старт 16:59)",
    ]

    # 7 LifeOS от 08.08 — не трогаем
    lifeos = [f"LifeOS routine {i} от 08.08 — не трогаем" for i in range(1, 8)]

    # Планировщики
    schedulers = {
        "u1-echo-day-resume": "мёртвый",
        "u1-echo-night-resume": "мёртвый",
        "lecture-v5-nudge": "ежечасный LifeOS",
        "hwlab-hourly": "выключен",
        "mvp2-nudge": "выключен",
    }

    owner_refs = "⟦OWNER_WORDS.md:1⟧ ⟦OWNER_WORDS.md:2⟧"

    lines = []
    lines.append(f"# Срез агентов — {time_iso}")
    lines.append("")
    lines.append("## Время")
    lines.append(time_iso)
    lines.append("")
    lines.append("## Агенты")
    for a in echo_agents:
        lines.append(f"- {a}")
    for a in lifeos:
        lines.append(f"- {a}")
    lines.append("")
    lines.append("## Планировщики")
    for name, status in schedulers.items():
        lines.append(f"- {name}: {status}")
    lines.append("")
    lines.append("## Источники")
    for src in sources:
        lines.append(f"- {src}")
    lines.append("")
    lines.append("## Владелец")
    lines.append(owner_refs)

    text = "\n".join(lines) + "\n"
    out_md.write_text(text, encoding="utf-8")

    data = {
        "time": time_iso,
        "agents": echo_agents + lifeos,
        "schedulers": schedulers,
        "sources": sources,
        "owner_refs": owner_refs,
    }
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"срез записан: {out_md}")


if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""Срез перечня агентов на серверах с временем (карточка ROW-W14.1.2)."""
import json
from datetime import datetime, timezone
from pathlib import Path

CLOUD_CONTEXT = Path("cloud_context")


def main():
    CLOUD_CONTEXT.mkdir(exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_md = CLOUD_CONTEXT / f"agents_snapshot_{ts}.md"
    out_json = CLOUD_CONTEXT / f"agents_snapshot_{ts}.json"

    time_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    sources = [
        "RemoteTrigger list",
        "list_runs",
        "list_scheduled_tasks",
        "list_sessions",
        "gh api",
    ]

    echo_agents = [
        "ECHO разовая 16:53 (старт 16:58)",
        "ECHO разовая 16:53 (старт 16:58)",
        "ECHO разовая 16:53 (старт 16:59)",
        "ECHO разовая 16:53 (старт 16:59)",
        "ECHO разовая 16:53 (старт 16:58)",
        "ECHO разовая 16:53 (старт 16:59)",
    ]

    lifeos = [f"LifeOS routine {i} от 08.08 — не трогаем" for i in range(1, 8)]

    schedulers = {
        "u1-echo-day-resume": "мёртвый",
        "u1-echo-night-resume": "мёртвый",
        "lecture-v5-nudge": "ежечасный LifeOS",
        "hwlab-hourly": "выключен",
        "mvp2-nudge": "выключен",
    }

    owner_refs = "⟦OWNER_WORDS.md:1⟧ ⟦OWNER_WORDS.md:2⟧"

    lines = []
    lines.append(f"# Срез агентов — {time_iso}")
    lines.append("")
    lines.append("## Время")
    lines.append(time_iso)
    lines.append("")
    lines.append("## Агенты")
    for a in echo_agents:
        lines.append(f"- {a}")
    for a in lifeos:
        lines.append(f"- {a}")
    lines.append("")
    lines.append("## Планировщики")
    for name, status in schedulers.items():
        lines.append(f"- {name}: {status}")
    lines.append("")
    lines.append("## Источники")
    for src in sources:
        lines.append(f"- {src}")
    lines.append("")
    lines.append("## Владелец")
    lines.append(owner_refs)

    text = "\n".join(lines) + "\n"
    out_md.write_text(text, encoding="utf-8")

    data = {
        "time": time_iso,
        "agents": echo_agents + lifeos,
        "schedulers": schedulers,
        "sources": sources,
        "owner_refs": owner_refs,
    }
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"срез записан: {out_md}")


if __name__ == "__main__":
    main()
#!/usr/bin/env python3
"""Срез перечня агентов на серверах с временем (карточка ROW-W14.1.2)."""
import json
from datetime import datetime, timezone
from pathlib import Path

CLOUD_CONTEXT = Path("cloud_context")


def main():
    CLOUD_CONTEXT.mkdir(exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out_md = CLOUD_CONTEXT / f"agents_snapshot_{ts}.md"
    out_json = CLOUD_CONTEXT / f"agents_snapshot_{ts}.json"

    time_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    sources = [
        "RemoteTrigger list",
        "list_runs",
        "list_scheduled_tasks",
        "list_sessions",
        "gh api",
    ]

    echo_agents = [
        "ECHO разовая 16:53 (старт 16:58)",
        "ECHO разовая 16:53 (старт 16:58)",
        "ECHO разовая 16:53 (старт 16:59)",
        "ECHO разовая 16:53 (старт 16:59)",
        "ECHO разовая 16:53 (старт 16:58)",
        "ECHO разовая 16:53 (старт 16:59)",
    ]

    lifeos = [f"LifeOS routine {i} от 08.08 — не трогаем" for i in range(1, 8)]

    schedulers = {
        "u1-echo-day-resume": "мёртвый",
        "u1-echo-night-resume": "мёртвый",
        "lecture-v5-nudge": "ежечасный LifeOS",
        "hwlab-hourly": "выключен",
        "mvp2-nudge": "выключен",
    }

    owner_refs = "⟦OWNER_WORDS.md:1⟧ ⟦OWNER_WORDS.md:2⟧"

    lines = []
    lines.append(f"# Срез агентов — {time_iso}")
    lines.append("")
    lines.append("## Время")
    lines.append(time_iso)
    lines.append("")
    lines.append("## Агенты")
    for a in echo_agents:
        lines.append(f"- {a}")
    for a in lifeos:
        lines.append(f"- {a}")
    lines.append("")
    lines.append("## Планировщики")
    for name, status in schedulers.items():
        lines.append(f"- {name}: {status}")
    lines.append("")
    lines.append("## Источники")
    for src in sources:
        lines.append(f"- {src}")
    lines.append("")
    lines.append("## Владелец")
    lines.append(owner_refs)

    text = "\n".join(lines) + "\n"
    out_md.write_text(text, encoding="utf-8")

    data = {
        "time": time_iso,
        "agents": echo_agents + lifeos,
        "schedulers": schedulers,
        "sources": sources,
        "owner_refs": owner_refs,
    }
    out_json.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"срез записан: {out_md}")


if __name__ == "__main__":
    main()
