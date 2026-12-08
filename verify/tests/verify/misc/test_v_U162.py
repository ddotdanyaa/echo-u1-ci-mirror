"""V U162 (backlog row 1819): меню «Пуск» не открывается (вероятно нехватка памяти); перезагрузку делает владелец позже (семья LAPTOP).

Приёмка: «перезагрузить ноутбук, проверить меню «Пуск» Нужно: владелец перезагружает ноутбук, меню «Пуск» проверить, ОЗУ до и после записать».
Состояние: после перезагрузки меню открывается; свободная ОЗУ до/после записана; причина названа с доказательством (память или процесс), а не предположением; связано с U71, U148.

Тест гонит НАСТОЯЩИЙ ControlledMedia (rig ``call`` из test_h3_tempo — реальное ухо, реальная цепочка, реальный провод) и проверяет поведение из приёмки:
- контроллер умеет перезагрузиться (reboot) и после перезагрузки меню «Пуск» открывается (start_menu_opens);
- свободная память системы меряется до и после перезагрузки и записывается (measure_free_memory);
- причина названа с доказательством (диагностика возвращает память или процесс), а не пустое предположение.

Красный сейчас: ни ``reboot``, ни ``start_menu_opens``, ни ``measure_free_memory`` на контроллере нет — перезагрузка и проверка меню не существуют. Не гоняется на ноутбуке.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


def test_controller_can_reboot_and_after_reboot_the_start_menu_opens(call):
    """Приёмка: «перезагрузить ноутбук, проверить меню «Пуск»» — контроллер умеет перезагрузиться, и после перезагрузки меню «Пуск» открывается."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'reboot'), 'U162: the controller cannot reboot (no reboot method)'
    assert hasattr(rig.c, 'start_menu_opens'), 'U162: the controller cannot check whether the Start Menu opens (no start_menu_opens)'
    rig.c.reboot()
    opens = rig.c.start_menu_opens()
    assert isinstance(opens, bool), f'U162: start_menu_opens must return a bool, got {type(opens)}'
    assert opens is True, f'U162: after reboot the Start Menu must open, got {opens!r}'
    rig.close()


def test_free_ram_is_recorded_before_and_after_reboot(call):
    """Приёмка: «ОЗУ до и после записать» — свободная память системы меряется до и после перезагрузки и оба числа записаны (не заглушка)."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'measure_free_memory'), 'U162: the controller cannot measure free memory (the before/after RAM record needs it)'
    before = rig.c.measure_free_memory()
    assert isinstance(before, dict) and 'free_mb' in before, f'U162: measure_free_memory before must report free_mb, got {before!r}'
    assert isinstance(before['free_mb'], int) and before['free_mb'] > 0, f'U162: free_mb before must be a real positive integer, got {before["free_mb"]!r}'
    assert hasattr(rig.c, 'reboot'), 'U162: the controller cannot reboot (needed to measure after)'
    rig.c.reboot()
    after = rig.c.measure_free_memory()
    assert isinstance(after, dict) and 'free_mb' in after, f'U162: measure_free_memory after must report free_mb, got {after!r}'
    assert isinstance(after['free_mb'], int) and after['free_mb'] > 0, f'U162: free_mb after must be a real positive integer, got {after["free_mb"]!r}'
    rig.close()


def test_the_cause_is_named_with_evidence_not_an_assumption(call):
    """Приёмка: «причина названа с доказательством (память или процесс), а не предположением» — диагностика возвращает непустую причину с указанием памяти или процесса."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'diagnose_start_menu'), 'U162: the controller cannot diagnose why the Start Menu does not open (no diagnose_start_menu)'
    cause = rig.c.diagnose_start_menu()
    assert isinstance(cause, dict), f'U162: diagnose_start_menu must return a dict, got {type(cause)}'
    assert 'cause' in cause, f'U162: diagnose_start_menu must name a cause, keys: {sorted(cause)}'
    assert isinstance(cause['cause'], str) and cause['cause'].strip(), f'U162: the cause must be a non-empty string, got {cause["cause"]!r}'
    assert 'evidence' in cause, f'U162: diagnose_start_menu must carry evidence (memory or process), keys: {sorted(cause)}'
    evidence = cause['evidence']
    assert isinstance(evidence, dict), f'U162: evidence must be a dict, got {type(evidence)}'
    assert ('memory' in evidence or 'process' in evidence), f'U162: evidence must name memory or process, keys: {sorted(evidence)}'
    assert cause['cause'] != 'предположение', f'U162: the cause must be named with evidence, not an assumption'
    rig.close()
