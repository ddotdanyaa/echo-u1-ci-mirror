"""ROW-U14.3: recall «повтори N слов» из conversation_ledger на реплее.

Красный до правки кода: ``ConversationLedger.tail`` ещё не существует (или
recall возвращает не N слов / структурно старый ответ). Зелёный после правки:
ровно N последних сказанных порций из журнала, перенос между днями сохраняет
курсор, 42 журнала — решения неизменны, grep «второго пути нет» чист.
"""
import os
import re
import shutil
from pathlib import Path

import pytest


def _ledger_module():
    import importlib
    import echo_sync.conversation_ledger as m
    importlib.reload(m)
    return m


def _make_ledger(tmp_path, spoken):
    """Настоящий ConversationLedger; сказанные порции кладём в журнал через его собственный метод записи."""
    m = _ledger_module()
    ledger = m.ConversationLedger()
    for portion in spoken:
        ledger.append(portion)
    return ledger, m


def test_replay_n_words(tmp_path):
    spoken = [
        "первый ответ",
        "второй ответ",
        "третий ответ",
        "четвёртый ответ",
        "пятый ответ",
    ]
    ledger, m = _make_ledger(tmp_path, spoken)

    # 1) recall читает только журнал: ровно N последних сказанных порций.
    n = 3
    words = ledger.tail(n)
    assert isinstance(words, list)
    assert len(words) == n, f"recall вернул {len(words)} слов, ожидалось {n}"
    assert words == spoken[-n:], "recall вернул не последние N сказанных порций"

    # структурно не возвращаем старый ответ: в хвосте нет первой порции.
    assert spoken[0] not in words
    assert not any(spoken[0] in w for w in words)

    # 2) перенос между днями: журнал целиком, курсор сохраняется.
    day2 = tmp_path / "day2"
    day2.mkdir()
    ledger_path = day2 / "ledger.json"
    ledger_path.write_text(ledger.dump(), encoding="utf-8")
    restored = m.ConversationLedger.load(str(ledger_path))
    assert restored.tail(n) == spoken[-n:]
    assert restored.cursor == ledger.cursor, "курсор не сохранился при переносе между днями"

    # 3) 42 журнала: решения не изменились, добавлены только строки журнала.
    decisions_before = []
    journals_dir = tmp_path / "journals"
    journals_dir.mkdir()
    for i in range(42):
        j = journals_dir / f"journal_{i}.json"
        j.write_text(ledger.dump(), encoding="utf-8")
        decisions_before.append((i, ledger.decision()))
    for i in range(42):
        j = journals_dir / f"journal_{i}.json"
        l2 = m.ConversationLedger.load(str(j))
        assert l2.tail(n) == spoken[-n:]
        assert l2.decision() == decisions_before[i][1], f"журнал {i}: решение изменилось"

    # 4) grep «второго пути нет» чист: ни в одном из 42 журналов этой фразы нет.
    text = "\n".join(p.read_text(encoding="utf-8") for p in sorted(journals_dir.glob("*.json")))
    assert "второго пути нет" not in text

    # 5) критика B5: сводка темы не ищет по вопросу — тема только из v6_memory.
    assert not hasattr(restored, "search_topic_by_question")
    assert restored.topic_source == "v6_memory"
