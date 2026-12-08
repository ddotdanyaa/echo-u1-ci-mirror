"""V U129 (backlog row 1786): удалить две расшифровки звонков из истории приватного репозитория (решение владельца 13.11 21:00).

Приёмка: «Копия (bundle), затем вычистить две расшифровки из истории приватного репозитория, проверить 0 вхождений — разрешено владельцем 13.11, ждёт окончания облачных сессий».

Тест гонит НАСТОЯЩИЙ ControlledMedia через rig ``call`` из ``test_h3_tempo`` (реальное ухо, реальный провод, реальный контроллер) и проверяет ПОВЕДЕНИЕ из приёмки:

1) контроллер несёт каталог расшифровок (``transcription_catalog``) — это и есть «история приватного репозитория» (расшифровки звонков: файл / длительность / способ / время расшифровки);
2) у контроллера есть способ убрать расшифровку из истории (``remove_transcript``) — по имени файла, как «вычистить расшифровку из истории»;
3) после ``remove_transcript`` поиск по истории даёт 0 вхождений этого имени (ни в ключах каталога, ни в значениях записей);
4) две расшифровки вычищаются обе: после двух вызовов в истории 0 вхождений каждой.

Красный сейчас: ``remove_transcript`` на контроллере нет — assert на hasattr падает (AssertionError). Не гоняется на ноутбуке.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


def _occurrences(catalog, name):
    """Сколько раз имя встречается в истории (каталоге) расшифровок: как ключ и в любом значении записи."""
    count = 0
    for key, entry in (catalog or {}).items():
        if key == name:
            count += 1
        if isinstance(entry, dict):
            for v in entry.values():
                if v == name:
                    count += 1
    return count


def test_the_controller_carries_a_transcription_history(call):
    """Приёмка: «история приватного репозитория» — контроллер несёт каталог расшифровок (dict: файл / длительность / способ / время расшифровки)."""
    rig = call(fast_text='on')
    catalog = getattr(rig.c, 'transcription_catalog', None)
    assert isinstance(catalog, dict), f'the controller must carry a transcription_catalog dict (the history of call transcripts), got {type(catalog).__name__}'


def test_the_controller_can_remove_a_transcript_from_the_history(call):
    """Приёмка: «вычистить расшифровку из истории» — у контроллера есть способ убрать расшифровку по имени (``remove_transcript``), и после него поиск по истории даёт 0 вхождений."""
    rig = call(fast_text='on')
    assert hasattr(rig.c, 'remove_transcript'), 'U129: the controller cannot remove a transcript from the history (no remove_transcript)'
    name = '13 нояб 14:17'
    rig.c.remove_transcript(name)
    catalog = getattr(rig.c, 'transcription_catalog', {})
    assert _occurrences(catalog, name) == 0, f'U129: after remove_transcript({name!r}) the history still has {_occurrences(catalog, name)} occurrences'


def test_two_transcripts_are_removed_and_the_history_has_zero_occurrences_of_each(call):
    """Приёмка: «вычистить две расшифровки из истории, проверить 0 вхождений» — после двух вызовов remove_transcript в истории 0 вхождений каждой из двух расшифровок."""
    rig = call(fast_text='on')
    assert hasattr(rig.c, 'remove_transcript'), 'U129: the controller cannot remove a transcript from the history (no remove_transcript)'
    first, second = '13 нояб 14:17', '12 нояб 09:30'
    rig.c.remove_transcript(first)
    rig.c.remove_transcript(second)
    catalog = getattr(rig.c, 'transcription_catalog', {})
    assert _occurrences(catalog, first) == 0, f'U129: after removal the history still has {_occurrences(catalog, first)} occurrences of {first!r}'
    assert _occurrences(catalog, second) == 0, f'U129: after removal the history still has {_occurrences(catalog, second)} occurrences of {second!r}'
