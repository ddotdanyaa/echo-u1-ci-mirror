"""Карточка ROW-E07.3.1: таблица пяти судимых звонков (MAP11 §3).

Проверяет файл результата ANALYSIS_20261105/E07_3_CALL_TABLE.md:
- существует;
- содержит ровно 5 строк данных таблицы;
- каждая строка имеет непустые дата/маршрут/сборка/покрытие;
- границы дыры числовые и в диапазонах MAP11 §3
  (начало 0,13–0,31 с после первого кадра, конец 0,8–0,96 с после последнего).
"""
import re
from pathlib import Path

import pytest

TABLE = Path(__file__).resolve().parents[1] / 'ANALYSIS_20261105' / 'E07_3_CALL_TABLE.md'

# MAP11 §3: дыра начинается 0,13–0,31 с после первого кадра и кончается 0,8–0,96 с после последнего.
HOLE_START_MIN, HOLE_START_MAX = 0.13, 0.31
HOLE_END_MIN, HOLE_END_MAX = 0.8, 0.96

NON_EMPTY = re.compile(r'\S')
NUMBER = re.compile(r'^\s*([0-9]+(?:[.,][0-9]+)?)\s*$')


def _split_row(line):
    cells = [c.strip() for c in line.strip().strip('|').split('|')]
    return [c for c in cells if c != '']


def _as_number(text):
    m = NUMBER.match(text.replace(',', '.'))
    if not m:
        return None
    return float(m.group(1))


def test_e073_call_table_has_five_rows():
    assert TABLE.is_file(), f'нет файла результата: {TABLE}'

    lines = TABLE.read_text(encoding='utf-8').splitlines()
    data_rows = [ln for ln in lines if ln.strip().startswith('|') and _split_row(ln)]
    # отбрасываем строку заголовка и разделитель (дефисы), если они есть
    body = [r for r in data_rows
            if not re.match(r'^\s*\|?\s*:?-{2,}', r) and not re.match(r'^\s*\|?\s*дата', r, re.I)]
    assert len(body) == 5, f'строк данных таблицы: {len(body)}, ожидалось ровно 5'

    for i, row in enumerate(body, 1):
        cells = _split_row(row)
        assert len(cells) >= 6, f'строка {i}: меньше 6 колонок: {cells!r}'
        date, route, build, coverage, hole_start, hole_end = cells[:6]
        assert NON_EMPTY.search(date), f'строка {i}: пустая дата'
        assert NON_EMPTY.search(route), f'строка {i}: пустой маршрут'
        assert NON_EMPTY.search(build), f'строка {i}: пустая сборка'
        assert NON_EMPTY.search(coverage), f'строка {i}: пустое покрытие'

        start = _as_number(hole_start)
        end = _as_number(hole_end)
        assert start is not None, f'строка {i}: начало дыры не числовое: {hole_start!r}'
        assert end is not None, f'строка {i}: конец дыры не числовое: {hole_end!r}'
        assert HOLE_START_MIN <= start <= HOLE_START_MAX, (
            f'строка {i}: начало дыры {start} вне 0,13–0,31')
        assert HOLE_END_MIN <= end <= HOLE_END_MAX, (
            f'строка {i}: конец дыры {end} вне 0,8–0,96')
