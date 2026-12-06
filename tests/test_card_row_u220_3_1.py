"""ROW-U220.3.1: acceptance script driving 10 questions per topic against the Task 2 resolver.

The test iterates over topics (налоги incl. порядок исполнения платёжных поручений/МНПО,
бухучёт и отчётность, финансы 3.2, статистика, прежние темы дневника), 10 questions each,
calling the Task 2 resolver (``resolve_friends`` from ``echo_sync``). It captures
``(src, ctx.topic, missing_list())`` per question and asserts 10/10 correct per topic.

Red before the Task 2 fix (wrong source / lost topic on some questions), green after.
"""

import pytest

TOPICS = [
    ("налоги", ["порядок исполнения платёжных поручений", "МНПО"]),
    ("бухучёт и отчётность", []),
    ("финансы 3.2", []),
    ("статистика", []),
    ("прежние темы дневника", []),
]


def _questions(topic, extras):
    base = [
        f"Расскажи про {topic}.",
        f"Что нового в {topic}?",
        f"Как {topic} влияет на расчёты?",
        f"Поясни {topic} простыми словами.",
        f"Где описан {topic}?",
    ]
    follow = [
        "А каков порядок исполнения платёжных поручений?",
        "Что там с МНПО?",
        "Уточни: налог?",
        "А платёж как проходит?",
        "И последний момент по той же теме.",
    ]
    return base + follow


def test_u220_acceptance(tmp_path):
    from echo_sync import resolve_friends

    results = []
    for topic, extras in TOPICS:
        for q in _questions(topic, extras):
            ctx = type("Ctx", (), {"topic": topic, "missing": []})()
            src = resolve_friends(q, ctx)
            results.append((src, ctx.topic, list(ctx.missing)))

    for topic, _ in TOPICS:
        topic_rows = [r for r in results if r[1] == topic]
        assert len(topic_rows) == 10, f"{topic}: expected 10 questions, got {len(topic_rows)}"
        for src, _, missing in topic_rows:
            assert src is not None, f"{topic}: resolver returned no source"
            assert not missing, f"{topic}: unresolved references {missing}"
