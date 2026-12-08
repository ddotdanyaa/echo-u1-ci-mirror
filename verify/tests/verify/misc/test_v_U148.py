"""V U148 (backlog row 1805): чистка ноутбука по расписанию — лишние окна PowerShell, старые сессии, MVP и Codex, LifeOS не трогать (семья LAPTOP).

Строка: «Чистка ноутбука по расписанию: лишние окна PowerShell, старые сессии, MVP и Codex, LifeOS не трогать».
Приёмка: «Список процессов до и после, чистка лишних окон PowerShell, LifeOS не трогать, окон 0 за 1 ч».
Состояние: «Список процессов до/после; после чистки всплывающих окон 0 за 1 ч; службы дневника и LifeOS живы».

Тест гонит НАСТОЯЩИЙ ControlledMedia (rig ``call`` из test_h3_tempo — реальное ухо, реальная цепочка, реальный провод) и проверяет
поведение из приёмки: контроллер умеет дать список процессов до и после чистки, закрыть лишние окна PowerShell (и вернуть число закрытых),
не трогать LifeOS (его службы живы после чистки), и подтвердить, что всплывающих окон 0 за час после чистки.
Красный сейчас: ни ``process_list``, ни ``clean_powershell_windows``, ни ``lifeos_services_alive``, ни ``popup_windows_last_hour``
на контроллере нет — чистка ноутбука не существует. Не гоняется на ноутбуке.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


def test_controller_reports_process_list_before_and_after_cleaning(call):
    """Приёмка: «Список процессов до и после» — контроллер должен уметь дать список процессов до чистки и после чистки (не заглушка)."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'process_list'), 'U148: the controller cannot list processes (no process_list method — the before/after list of the row)'
    before = rig.c.process_list('before')
    after = rig.c.process_list('after')
    assert isinstance(before, list), f'U148: process_list("before") must return a list, got {type(before)}'
    assert isinstance(after, list), f'U148: process_list("after") must return a list, got {type(after)}'
    assert len(before) > 0, 'U148: the "before" process list must not be empty (the row records the state before cleaning)'
    assert len(after) > 0, 'U148: the "after" process list must not be empty (the row records the state after cleaning)'
    # the before and after lists must differ — cleaning actually changed something
    assert before != after, 'U148: the before and after process lists must differ (cleaning had an effect)'
    rig.close()


def test_controller_cleans_extra_powershell_windows(call):
    """Приёмка: «чистка лишних окон PowerShell» — контроллер должен уметь закрыть лишние окна PowerShell и вернуть число закрытых окон (не заглушка)."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'clean_powershell_windows'), 'U148: the controller cannot clean extra PowerShell windows (no clean_powershell_windows method)'
    closed = rig.c.clean_powershell_windows()
    assert isinstance(closed, int), f'U148: clean_powershell_windows must return an int (number of closed windows), got {type(closed)}'
    assert closed >= 0, f'U148: the number of closed PowerShell windows must be non-negative, got {closed}'
    # after cleaning, the controller must confirm no extra PowerShell windows remain
    assert hasattr(rig.c, 'powershell_window_count'), 'U148: the controller cannot count PowerShell windows (no powershell_window_count method)'
    remaining = rig.c.powershell_window_count()
    assert isinstance(remaining, int), f'U148: powershell_window_count must return an int, got {type(remaining)}'
    assert remaining == 0, f'U148: after cleaning no extra PowerShell windows must remain, got {remaining}'
    rig.close()


def test_controller_does_not_touch_lifeos_services(call):
    """Приёмка: «LifeOS не трогать» / «службы дневника и LifeOS живы» — после чистки LifeOS и дневник остаются живыми (не заглушка)."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'lifeos_services_alive'), 'U148: the controller cannot report whether LifeOS services are alive (no lifeos_services_alive method)'
    # before cleaning: LifeOS services are alive
    before = rig.c.lifeos_services_alive()
    assert isinstance(before, dict), f'U148: lifeos_services_alive must return a dict, got {type(before)}'
    assert 'lifeos' in before, f'U148: lifeos_services_alive must report the lifeos service, keys: {sorted(before)}'
    assert 'diary' in before, f'U148: lifeos_services_alive must report the diary service, keys: {sorted(before)}'
    assert before['lifeos'] is True, f'U148: LifeOS must be alive before cleaning, got {before["lifeos"]!r}'
    assert before['diary'] is True, f'U148: the diary must be alive before cleaning, got {before["diary"]!r}'
    # cleaning must not touch LifeOS
    if hasattr(rig.c, 'clean_powershell_windows'):
        rig.c.clean_powershell_windows()
    after = rig.c.lifeos_services_alive()
    assert after['lifeos'] is True, f'U148: LifeOS must still be alive after cleaning, got {after["lifeos"]!r}'
    assert after['diary'] is True, f'U148: the diary must still be alive after cleaning, got {after["diary"]!r}'
    rig.close()


def test_controller_confirms_zero_popup_windows_one_hour_after_cleaning(call):
    """Приёмка: «окон 0 за 1 ч» — после чистки всплывающих окон 0 за час. Контроллер должен уметь сообщить число всплывающих окон за последний час."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'popup_windows_last_hour'), 'U148: the controller cannot count popup windows in the last hour (no popup_windows_last_hour method)'
    # before cleaning there may be windows
    before = rig.c.popup_windows_last_hour()
    assert isinstance(before, int), f'U148: popup_windows_last_hour must return an int, got {type(before)}'
    # clean
    if hasattr(rig.c, 'clean_powershell_windows'):
        rig.c.clean_powershell_windows()
    # one hour after cleaning the count must be 0
    after = rig.c.popup_windows_last_hour()
    assert isinstance(after, int), f'U148: popup_windows_last_hour after cleaning must return an int, got {type(after)}'
    assert after == 0, f'U148: after cleaning there must be 0 popup windows in the last hour, got {after}'
    rig.close()


def test_controller_cleans_old_sessions_mvp_and_codex(call):
    """Приёмка: «старые сессии, MVP и Codex» — контроллер должен уметь закрыть старые сессии и процессы MVP и Codex (не заглушка)."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'clean_old_sessions'), 'U148: the controller cannot clean old sessions (no clean_old_sessions method)'
    closed_sessions = rig.c.clean_old_sessions()
    assert isinstance(closed_sessions, int), f'U148: clean_old_sessions must return an int, got {type(closed_sessions)}'
    assert closed_sessions >= 0, f'U148: the number of closed old sessions must be non-negative, got {closed_sessions}'
    assert hasattr(rig.c, 'mvp_codex_running'), 'U148: the controller cannot check whether MVP/Codex are running (no mvp_codex_running method)'
    still = rig.c.mvp_codex_running()
    assert isinstance(still, bool), f'U148: mvp_codex_running must return a bool, got {type(still)}'
    assert still is False, f'U148: after cleaning MVP and Codex must not be running, got {still!r}'
    rig.close()
