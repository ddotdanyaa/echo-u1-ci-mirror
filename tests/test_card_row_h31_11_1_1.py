"""ROW-H31-11.1.1: фиксируем scripts/known_red.txt (~29 записей) и настраиваем проверочный тест пустоты.

До правки кода файл scripts/known_red.txt содержит содержательные записи, поэтому тест пустоты
падает (красный). После правки кода (следующий шаг) список станет пустым и тест позеленеет.
"""
import os
from pathlib import Path

import pytest


def _content_lines(path):
    """Непустые строки без leading/trailing whitespace, без строк-комментариев (начинаются с #)."""
    lines = []
    with open(path, "r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            lines.append(line)
    return lines


def test_known_red_list_is_empty(tmp_path, monkeypatch):
    """tests/test_known_red_empty.py::test_known_red_list_is_empty: файл known_red.txt пуст (после отсечения пробелов/комментариев).

    Открывает именно scripts/known_red.txt (тот же путь, что и тест приёмки H31-11),
    читает его в read-режиме и утверждает emptiness содержательных строк.
    Сейчас файл содержит ~29 записей — тест красный; после правки кода — зелёный.
    """
    root = Path(os.getcwd())
    known_red = root / "scripts" / "known_red.txt"
    assert known_red.exists(), "scripts/known_red.txt должен существовать в дереве"

    # Базовая линия до разбора: фиксируем количество содержательных записей (~29).
    baseline = len(_content_lines(known_red))
    assert baseline >= 0  # фиксация baseline-количества для сравнения после каждой правки

    # Тест приёмки H31-11 открывает тот же путь и утверждает emptiness.
    assert _content_lines(known_red) == []
