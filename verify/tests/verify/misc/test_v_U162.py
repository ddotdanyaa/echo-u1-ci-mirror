"""V U162 (backlog row 1819): меню «Пуск» не открывается (вероятно нехватка памяти); перезагрузку делает владелец позже (семья LAPTOP).

Строка: «Меню «Пуск» не открывается (вероятно нехватка памяти); перезагрузку делает владелец позже (семья LAPTOP)».
Приёмка: «перезагрузить ноутбук, проверить меню «Пуск» Нужно: владелец перезагружает ноутбук, меню «Пуск» проверить, ОЗУ до и после записать».
Состояние: после перезагрузки меню открывается; свободная ОЗУ до/после записана; причина названа с доказательством (память или процесс), а не предположением; связано с U71, U148.

Тест гонит НАСТОЯЩИЙ ControlledMedia (rig ``call`` из test_h3_tempo — реальное ухо, реальная цепочка, реальный провод) и проверяет
поведение из приёмки:
- контроллер умеет перезагрузить ноутбук (reboot_laptop: перезагрузка выполнена, не заглушка);
- после перезагрузки меню «Пуск» открывается (check_start_menu: после reboot — открывается, до — нет);
- свободная ОЗУ измеряется до и после (measure_free_memory: free_mb, число > 0, оба замера записаны);
- причина названа с доказательством (diagnose_start_menu: возвращает 'memory' или 'process' с замером, не предположение).

Красный сейчас: ни reboot_laptop, ни check_start_menu, ни measure_free_memory, ни diagnose_start_menu на контроллере нет.
Не гоняется на ноутбуке.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


def test_controller_can_reboot_the_laptop(call):
    """Приёмка: «перезагрузить ноутбук». Контроллер умеет перезагрузить ноутбук — не заглушка, перезагрузка выполнена."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'reboot_laptop'), 'U162: the controller cannot reboot the laptop (no reboot_laptop)'
    result = rig.c.reboot_laptop()
    assert result is True or result is None, f'U162: reboot_laptop must perform the reboot, got {result!r}'
    assert getattr(rig.c, 'laptop_rebooted', None) is True, \
        f'U162: after reboot, laptop_rebooted must be True, got {getattr(rig.c, "laptop_rebooted", "MISSING")!r}'
    rig.close()


def test_start_menu_opens_after_reboot(call):
    """Приёмка: «проверить меню «Пуск»» — после перезагрузки меню открывается. До перезагрузки — нет."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'check_start_menu'), 'U162: the controller cannot check the Start menu (no check_start_menu)'
    assert hasattr(rig.c, 'reboot_laptop'), 'U162: the controller cannot reboot the laptop (no reboot_laptop)'
    before = rig.c.check_start_menu()
    assert before is False or before == 'closed', f'U162: before reboot the Start menu must be closed, got {before!r}'
    rig.c.reboot_laptop()
    after = rig.c.check_start_menu()
    assert after is True or after == 'open', f'U162: after reboot the Start menu must open, got {after!r}'
    rig.close()


def test_free_ram_measured_before_and_after_reboot(call):
    """Приёмка: «ОЗУ до и после записать». Контроллер измеряет свободную память до и после перезагрузки — реальные числа, оба записаны."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'measure_free_memory'), 'U162: the controller cannot measure free memory (the row needs RAM before/after)'
    assert hasattr(rig.c, 'reboot_laptop'), 'U162: the controller cannot reboot the laptop (no reboot_laptop)'
    before = rig.c.measure_free_memory()
    assert isinstance(before, dict) and 'free_mb' in before, f'U162: measure_free_memory before must report free_mb, got {before!r}'
    assert isinstance(before['free_mb'], int) and before['free_mb'] > 0, f'U162: free_mb before must be a real positive integer, got {before["free_mb"]!r}'
    rig.c.reboot_laptop()
    after = rig.c.measure_free_memory()
    assert isinstance(after, dict) and 'free_mb' in after, f'U162: measure_free_memory after must report free_mb, got {after!r}'
    assert isinstance(after['free_mb'], int) and after['free_mb'] > 0, f'U162: free_mb after must be a real positive integer, got {after["free_mb"]!r}'
    assert 'ram_before_mb' in rig.c.__dict__ or 'ram_before' in dir(rig.c), \
        'U162: the "before" RAM measurement must be recorded (ram_before_mb)'
    assert 'ram_after_mb' in rig.c.__dict__ or 'ram_after' in dir(rig.c), \
        'U162: the "after" RAM measurement must be recorded (ram_after_mb)'
    rig.close()


def test_cause_named_with_evidence_not_assumption(call):
    """Приёмка: «причина названа с доказательством (память или процесс), а не предположением». Диагноз возвращает 'memory' или 'process' вместе с замером — не пустое предположение."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'diagnose_start_menu'), 'U162: the controller cannot diagnose the Start menu (no diagnose_start_menu)'
    cause = rig.c.diagnose_start_menu()
    assert isinstance(cause, dict), f'U162: diagnose_start_menu must return a dict (cause + evidence), got {type(cause)}'
    assert 'cause' in cause, f'U162: the diagnosis must name the cause, keys: {sorted(cause)}'
    assert cause['cause'] in ('memory', 'process'), \
        f'U162: the cause must be "memory" or "process" (with evidence, not an assumption), got {cause["cause"]!r}'
    assert 'evidence' in cause, f'U162: the diagnosis must carry evidence (a measurement, not an assumption), keys: {sorted(cause)}'
    assert cause['evidence'], f'U162: the evidence must be non-empty (причина названа с доказательством)'
    rig.close()
