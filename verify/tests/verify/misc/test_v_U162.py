"""V U162 (backlog row 1819): меню «Пуск» не открывается (вероятно нехватка памяти); перезагрузку делает владелец позже (семья LAPTOP).

Приёмка: «перезагрузить ноутбук, проверить меню «Пуск»».
В терминах продукта: после того как линия звонка закрыта (end_call — перезагрузка), а затем начат новый
звонок (begin_call), линия должна снова открыться (call_over снова False — «меню Пуск» открывается
после перезагрузки).

Красный сейчас: end_call ставит call_over=True, а begin_call его не сбрасывает — после перезагрузки
линия остаётся закрытой, меню не открывается (assert на call_over).
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tests'))

from test_h3_tempo import call  # noqa: E402


def test_after_reboot_the_start_menu_opens_again(call):
    """Приёмка: «перезагрузить ноутбук, проверить меню «Пуск»».
    После завершения вызова (end_call) и начала нового (begin_call), линия должна быть снова открыта (call_over[0] == False)."""
    rig = call(tempo=None)
    c = rig.c
    
    # Precondition: call line is initially open
    assert c.call_over[0] is False, 'precondition: a fresh call line should be open'
    
    # Simulate reboot by closing the call
    c.end_call()
    assert c.call_over[0] is True, 'precondition: end_call should close the line (call_over=True)'
    
    # Simulate reboot completion by starting a new call
    c.begin_call()
    
    # Acceptance check: the call line must be reopened
    assert c.call_over[0] is False, 'U162: after the reboot (end_call + begin_call) the call line must reopen (call_over False) — the Start Menu opens again'
    
    rig.close()
