"""Карточка ROW-E07.3.2: рычаги закрытия микрофона во время воспроизведения.

Проверка из карточки: ``pytest::test_e073_levers_have_code_refs`` — файл результата
``E07_3_LEVERS.md`` содержит 1–2 рычага, и у каждого есть ссылка вида «файл:строка»
(например, ``GeminiLiveConversationController.swift:1168-1177``) или явная ссылка на запись.
Красный до правки: рычагов нет или ссылок нет. Зелёный после: 1–2 рычага с валидными ссылками.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEVERS_FILE = ROOT / 'E07_3_LEVERS.md'

# «файл:строка» — имя файла с расширением, двоеточие, номер строки или диапазон строк.
CODE_REF = re.compile(r'\b[\w./-]+\.(swift|py|md|txt):\d+(-\d+)?\b')
RECORD_REF = re.compile(r'(запись|record|log|trace)[:\s]+[\w./-]+', re.IGNORECASE)


def _levers():
    text = LEVERS_FILE.read_text(encoding='utf-8')
    # Рычаг — непустая строка, начинающаяся с маркера («-», «*», «1.» …) или содержащая ссылку.
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return [ln for ln in lines if ln.startswith(('- ', '* ', '1.', '2.')) or CODE_REF.search(ln)]


def test_e073_levers_have_code_refs():
    assert LEVERS_FILE.exists(), 'E07_3_LEVERS.md ещё не создан — рычаги не выведены'
    levers = _levers()
    assert 1 <= len(levers) <= 2, f'ожидается 1–2 рычага, найдено {len(levers)}: {levers}'
    for lever in levers:
        assert CODE_REF.search(lever) or RECORD_REF.search(lever), (
            f'рычаг без ссылки «файл:строка» или на запись: {lever!r}'
        )
