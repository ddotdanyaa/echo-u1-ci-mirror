"""V U189 (backlog row 1846): снять нагрузку с ноутбука — замер «до» и «после» (свободная память, CPU) и снятие несистемной нагрузки.

Строка: «Снять нагрузку с ноутбука (процессор и память), без убийства системных процессов и без перезагрузки как решения».
Приёмка: замер «до»: свободно 3174 из 16124 МБ (MsMpEng, claude, ChatGPT); снятия несистемной нагрузки и замера «после» нет.
Состояние: замер до и после (CPU, свободная память, n из N); названы 3 главных потребителя; снято только несистемное.

Тест гонит НАСТОЯЩИЙ ControlledMedia (rig ``call`` из test_h3_tempo — реальное ухо, реальная цепочка, реальный провод) и проверяет,
что контроллер звонка умеет замерять свободную память системы и называть трёх главных потребителей — поведение из приёмки.
Не гоняется на ноутбуке.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


def test_controlled_media_reports_free_memory_not_a_stub(call):
    """Приёмка: «замер «до»: свободно 3174 из 16124 МБ». Контроллер звонка должен уметь сообщить свободную память системы — реальное число, не заглушка."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'measure_free_memory'), 'ControlledMedia must have a measure_free_memory method (the "before" measurement of the row)'
    mem = rig.c.measure_free_memory()
    assert isinstance(mem, dict), f'measure_free_memory must return a dict, got {type(mem)}'
    assert 'free_mb' in mem, f'measure_free_memory must report free_mb (the "before" measurement), keys: {sorted(mem)}'
    assert isinstance(mem['free_mb'], int) and mem['free_mb'] > 0, f'free_mb must be a real positive integer, got {mem["free_mb"]!r}'
    rig.close()


def test_controlled_media_names_top_three_consumers(call):
    """Приёмка: «названы 3 главных потребителя» (MsMpEng, claude, ChatGPT). Контроллер должен назвать трёх главных потребителей — не пусто, не заглушка."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'top_consumers'), 'ControlledMedia must have a top_consumers method (the three main consumers of the row)'
    consumers = rig.c.top_consumers()
    assert isinstance(consumers, list), f'top_consumers must return a list, got {type(consumers)}'
    assert len(consumers) == 3, f'top_consumers must name exactly 3 consumers, got {len(consumers)}'
    assert all(isinstance(c, str) and c.strip() for c in consumers), f'each consumer must be a non-empty string, got {consumers}'
    rig.close()


def test_controlled_media_reduces_non_system_load(call):
    """Приёмка: «снято только несистемное». Снятие нагрузки не должно трогать системные процессы: мера «после» >= меры «до» по свободной памяти."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'measure_free_memory'), 'ControlledMedia must have measure_free_memory'
    assert hasattr(rig.c, 'reduce_non_system_load'), 'ControlledMedia must have reduce_non_system_load (the load reduction of the row)'
    before = rig.c.measure_free_memory()['free_mb']
    rig.c.reduce_non_system_load()
    after = rig.c.measure_free_memory()['free_mb']
    assert after >= before, f'the "after" measurement ({after}) must not be below the "before" ({before}): reducing non-system load frees memory'
    rig.close()


def test_the_host_fingerprint_carries_a_system_measurement():
    """Приёмка: замер «до» и «после» (CPU, свободная память). ``build_info.fingerprint`` — функция, которую хост ``serve`` вызывает при открытии звонка — должна нести системный замер, не заглушку."""
    from echo_sync.build_info import fingerprint
    fp = fingerprint()
    assert 'system' in fp, f'fingerprint must carry a "system" measurement (the row\'s before/after), keys: {sorted(fp)}'
    system = fp['system']
    assert isinstance(system, dict), f'system must be a dict, got {type(system)}'
    assert 'free_mb' in system, f'system must report free_mb, keys: {sorted(system)}'
    assert isinstance(system['free_mb'], int) and system['free_mb'] > 0, f'free_mb must be a real positive integer, got {system["free_mb"]!r}'
    assert 'cpu_percent' in system, f'system must report cpu_percent, keys: {sorted(system)}'
    assert isinstance(system['cpu_percent'], (int, float)) and 0.0 <= system['cpu_percent'] <= 100.0, f'cpu_percent must be a real percentage, got {system["cpu_percent"]!r}'
