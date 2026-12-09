"""V U162 (backlog row 1819): меню «Пуск» не открывается (вероятно нехватка памяти); перезагрузку делает владелец позже (семья LAPTOP).

Приёмка (одна проверка): «перезагрузить ноутбук, проверить меню «Пуск»».
В терминах продукта: после того как линия звонка закрыта (end_call — перезагрузка), а затем начат новый
звонок (begin_call), линия должна снова открыться (call_over снова False — «меню Пуск» открывается
после перезагрузки). Тест гонит НАСТОЯЩИЙ ControlledMedia (settings реального профиля) и проверяет
поведение из приёмки, а не наличие строки кода.

Красный сейчас: end_call ставит call_over=True, а begin_call его не сбрасывает — после перезагрузки
линия остаётся закрытой, меню не открывается (assert на call_over). Не гоняется на ноутбуке.
"""
from pathlib import Path

from echo_sync.controlled_media import ControlledMedia
from echo_sync.settings import resolve


def test_after_reboot_the_start_menu_opens_again():
    rig = ControlledMedia(Path('/tmp/_u162.db'), session_id='u162', settings=resolve({'local_ear': 'act'}))
    before = rig.call_over[0]
    assert before is False, 'precondition: a fresh call line is open'
    rig.end_call()                            # перезагрузка: закрыть линию
    assert rig.call_over[0] is True, 'precondition: end_call closed the line'
    rig.begin_call()                          # перезагрузка: начать новый звонок (линия должна снова открыться)
    assert rig.call_over[0] is False, 'U162: after the reboot (end_call + begin_call) the call line must reopen (call_over False) — the Start Menu opens again'
