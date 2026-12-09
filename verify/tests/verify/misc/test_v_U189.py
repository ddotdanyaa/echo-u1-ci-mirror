import pytest
from test_h3_tempo import call

def test_controlled_media_reports_and_reduces_system_load(call):
    """
    Приёмка: замер «до» и «после» (CPU, свободная память, n из N);
    названы 3 главных потребителя; снято только несистемное.
    """
    rig = call(tempo=None)
    
    # Check reporting
    assert hasattr(rig.c, 'report_system_load'), "ControlledMedia must have report_system_load"
    before = rig.c.report_system_load()
    assert isinstance(before, dict)
    assert 'cpu_percent' in before
    assert 'free_mb' in before
    assert 'top_consumers' in before and len(before['top_consumers']) == 3
    
    # Check reduction
    assert hasattr(rig.c, 'reduce_non_system_load'), "ControlledMedia must have reduce_non_system_load"
    rig.c.reduce_non_system_load()
    after = rig.c.report_system_load()
    
    assert after['free_mb'] >= before['free_mb'], "Memory should not decrease after reduction"
    rig.close()
