import pytest
from test_h3_tempo import call

def test_controlled_media_reports_and_reduces_system_load(call):
    """
    Приёмка: замер «до» и «после» (CPU, свободная память, n из N);
    названы 3 главных потребителя; снято только несистемное.
    ControlledMedia должен уметь замерять свободную память и CPU,
    называть трёх главных потребителей и снимать несистемную нагрузку.
    """
    rig = call(tempo=None)
    
    # The controller must be able to report system load (the "before" measurement)
    assert hasattr(rig.c, 'report_system_load'), (
        'ControlledMedia must have report_system_load (the "before" measurement of the row)'
    )
    before = rig.c.report_system_load()
    assert isinstance(before, dict), f'report_system_load must return a dict, got {type(before)}'
    assert 'cpu_percent' in before, f'before must report cpu_percent, keys: {sorted(before)}'
    assert isinstance(before['cpu_percent'], (int, float)) and 0.0 <= before['cpu_percent'] <= 100.0, (
        f'cpu_percent must be a real percentage, got {before["cpu_percent"]!r}'
    )
    assert 'free_mb' in before, f'before must report free_mb, keys: {sorted(before)}'
    assert isinstance(before['free_mb'], int) and before['free_mb'] > 0, (
        f'free_mb must be a real positive integer, got {before["free_mb"]!r}'
    )
    assert 'top_consumers' in before, f'before must report top_consumers, keys: {sorted(before)}'
    consumers = before['top_consumers']
    assert isinstance(consumers, list) and len(consumers) == 3, (
        f'top_consumers must name exactly 3 consumers, got {consumers!r}'
    )
    assert all(isinstance(c, str) and c.strip() for c in consumers), (
        f'each consumer must be a non-empty string, got {consumers}'
    )
    
    # The controller must be able to reduce non-system load (the row's action)
    assert hasattr(rig.c, 'reduce_non_system_load'), (
        'ControlledMedia must have reduce_non_system_load (the load reduction of the row)'
    )
    rig.c.reduce_non_system_load()
    after = rig.c.report_system_load()
    assert after['free_mb'] >= before['free_mb'], (
        f'the "after" free memory ({after["free_mb"]}) must not be below the "before" ({before["free_mb"]}): '
        'reducing non-system load frees memory'
    )
    rig.close()
