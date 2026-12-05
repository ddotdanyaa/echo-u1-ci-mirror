#!/usr/bin/env python3
"""ROW-U182.2: проверочный скрипт поля «Как сказал владелец».

Считает строки BACKLOG_ECHO.md с заполненным полем «Как сказал владелец»
в последней ячейке. При добавлении/правке новой строки без поля возвращает
ненулевой код и печатает ID строки.
"""

import re
import sys


def _last_cell(row):
    """Последняя ячейка строки таблицы (по разделителю '|')."""
    parts = [p.strip() for p in row.split('|') if p.strip()]
    return parts[-1] if parts else ''


def _has_owner_field(cell):
    """Непустое поле «Как сказал владелец» в ячейке."""
    return bool(re.search(r'Как сказал владелец', cell)) and cell.strip() != ''


def _row_id(row):
    """ID строки (второе поле) для вывода при отклонении."""
    parts = [p.strip() for p in row.split('|')]
    return parts[1] if len(parts) > 1 else ''


def count_filled(backlog_path):
    """Число строк с заполненным полем «Как сказал владелец»."""
    filled = 0
    with open(backlog_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line.startswith('|'):
                continue
            if _has_owner_field(_last_cell(line)):
                filled += 1
    return filled


def main(argv):
    if len(argv) < 2:
        print('usage: check_owner_field.py BACKLOG_ECHO.md [new_row]')
        return 2
    backlog = argv[1]
    if len(argv) > 2:
        new_row = argv[2]
        if not _has_owner_field(_last_cell(new_row)):
            print(_row_id(new_row))
            return 1
        return 0
    print(count_filled(backlog))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
