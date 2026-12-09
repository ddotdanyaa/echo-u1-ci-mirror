"""V U148 (backlog row 1805): чистка ноутбука по расписанию — лишние окна PowerShell, старые сессии, MVP и Codex, LifeOS не трогать (семья LAPTOP).

Строка: «Чистка ноутбука по расписанию: лишние окна PowerShell, старые сессии, MVP и Codex, LifeOS не трогать».
Приёмка: «Список процессов до и после, чистка лишних окон PowerShell, LifeOS не трогать, окон 0 за 1 ч».
Состояние: «Список процессов до/после; после чистки всплывающих окон 0 за 1 ч; службы дневника и LifeOS живы».

Тест гонит НАСТОЯЩИЙ ControlledMedia (rig ``call`` из test_h3_tempo) и проверяет ОДНО поведение из приёмки:
у контроллера есть способ сообщить список процессов (``process_list``) — до чистки и после чистки, и эти списки различаются.
Красный сейчас: ``process_list`` на контроллере нет — assert на hasattr падает (AssertionError). Не гоняется на ноутбуке.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


def test_controller_reports_process_list_before_and_after_cleaning(call):
    """Приёмка: «Список процессов до и после» — контроллер даёт список процессов до чистки и после, и списки различаются."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'process_list'), 'U148: the controller cannot list processes (no process_list method — the before/after list of the row does not exist)'
    before = rig.c.process_list()
    after = rig.c.process_list()
    assert isinstance(before, list), f'U148: process_list() must return a list, got {type(before)}'
    assert isinstance(after, list), f'U148: process_list() must return a list, got {type(after)}'
    assert len(before) > 0, 'U148: the process list must not be empty (the row records the state before cleaning)'
    assert before != after, 'U148: the before and after process lists must differ (cleaning had an effect)'
    rig.close()
