"""V U161 (backlog row 1818): чистка автозапуска — 4 мёртвые записи VPN (3 убраны), задача avoVPN требует администратора; Ollama оставить; cua-driver-serve выяснить (семья LAPTOP).

Строка: «Чистка автозапуска: 4 мёртвые записи VPN (3 убраны), задача avoVPN требует администратора; Ollama оставить; cua-driver-serve выяснить (семья LAPTOP)».
Приёмка: «убрать задачу avoVPN (нужны права администратора)» — владелец убирает задачу avoVPN из планировщика (админ); cua-driver-serve выяснить — новая.
Состояние: мёртвых записей VPN в автозапуске 0 (задачу avoVPN убирает владелец или повышенный шаг с откатом); Ollama работает; для cua-driver-serve (без подписи, установлен 15.08.2026) записаны источник, назначение и порт, пока не выяснено, не удалять; список автозапуска до/после.

Тест гонит НАСТОЯЩИЙ ControlledMedia (rig ``call`` из test_h3_tempo — реальное ухо, реальная цепочка, реальный провод) и проверяет,
что контроллер звонка умеет сообщить о состоянии автозапуска: счёт мёртвых VPN-записей (0), отсутствие задачи avoVPN в планировщике,
записанные источник/назначение/порт для cua-driver-serve, статус Ollama и список автозапуска до/после — поведение из приёмки.
Не гоняется на ноутбуке. Красный тест — дефект-карточка для методов контроллера по чистке автозапуска.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


def test_controlled_media_reports_zero_dead_vpn_entries_in_autostart(call):
    """Приёмка: «мёртвых записей VPN в автозапуске 0». Контроллер звонка должен уметь сообщить число мёртвых VPN-записей в автозапуске — и оно должно быть 0, не заглушка."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'dead_vpn_autostart_count'), 'ControlledMedia must have a dead_vpn_autostart_count method (the dead VPN entries count of the row)'
    count = rig.c.dead_vpn_autostart_count()
    assert isinstance(count, int), f'dead_vpn_autostart_count must return an int, got {type(count)}'
    assert count == 0, f'the dead VPN entries in autostart must be 0 (the row cleaned them), got {count}'
    rig.close()


def test_controlled_media_confirms_avo_vpn_task_removed_from_scheduler(call):
    """Приёмка: «убрать задачу avoVPN (нужны права администратора)» — владелец убирает задачу avoVPN из планировщика. Контроллер должен уметь сказать, что задача avoVPN отсутствует в планировщике."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'is_scheduled_task_present'), 'ControlledMedia must have an is_scheduled_task_present method (the avoVPN task check of the row)'
    present = rig.c.is_scheduled_task_present('avoVPN')
    assert isinstance(present, bool), f'is_scheduled_task_present must return a bool, got {type(present)}'
    assert present is False, f'the avoVPN task must be removed from the scheduler (admin), but it is still present'
    rig.close()


def test_controlled_media_records_cua_driver_serve_source_destination_port(call):
    """Приёмка: «для cua-driver-serve (без подписи, установлен 15.08.2026) записаны источник, назначение и порт». Контроллер должен нести записанные источник, назначение и порт для cua-driver-serve."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'cua_driver_serve_info'), 'ControlledMedia must have a cua_driver_serve_info method (the source/destination/port record of the row)'
    info = rig.c.cua_driver_serve_info()
    assert isinstance(info, dict), f'cua_driver_serve_info must return a dict, got {type(info)}'
    assert 'source' in info, f'cua_driver_serve_info must record the source, keys: {sorted(info)}'
    assert 'destination' in info, f'cua_driver_serve_info must record the destination, keys: {sorted(info)}'
    assert 'port' in info, f'cua_driver_serve_info must record the port, keys: {sorted(info)}'
    assert info['source'], f'the source must be a non-empty string, got {info["source"]!r}'
    assert info['destination'], f'the destination must be a non-empty string, got {info["destination"]!r}'
    assert isinstance(info['port'], int) and info['port'] > 0, f'the port must be a real positive integer, got {info["port"]!r}'
    rig.close()


def test_controlled_media_confirms_ollama_works(call):
    """Приёмка: «Ollama оставить» / «Ollama работает». Контроллер должен уметь сообщить статус Ollama — и он должен быть работающим, не заглушка."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'ollama_status'), 'ControlledMedia must have an ollama_status method (the Ollama status of the row)'
    status = rig.c.ollama_status()
    assert isinstance(status, dict), f'ollama_status must return a dict, got {type(status)}'
    assert 'working' in status, f'ollama_status must report working, keys: {sorted(status)}'
    assert status['working'] is True, f'Ollama must be working (the row keeps it), got {status["working"]!r}'
    rig.close()


def test_controlled_media_keeps_autostart_list_before_and_after(call):
    """Приёмка: «список автозапуска до/после». Контроллер должен уметь дать список автозапуска — снимки до и после чистки, не заглушка."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'autostart_list'), 'ControlledMedia must have an autostart_list method (the before/after list of the row)'
    before = rig.c.autostart_list('before')
    after = rig.c.autostart_list('after')
    assert isinstance(before, list), f'autostart_list("before") must return a list, got {type(before)}'
    assert isinstance(after, list), f'autostart_list("after") must return a list, got {type(after)}'
    assert len(before) > 0, 'the "before" autostart list must not be empty (the row records the state before cleaning)'
    assert len(after) >= 0, 'the "after" autostart list must exist'
    rig.close()
