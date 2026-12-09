import pytest
from test_h3_tempo import call

def test_u148_process_cleaning_workflow(call):
    """
    Acceptance: 'Список процессов до и после, чистка лишних окон PowerShell, LifeOS не трогать'
    Verify that the controller provides process lists and demonstrates cleaning behavior.
    """
    rig = call()
    # Check if process_list exists
    assert hasattr(rig.c, 'process_list'), "Controller must have process_list method"
    
    # Get initial state
    before = rig.c.process_list()
    assert isinstance(before, list), "process_list should return a list"
    assert len(before) > 0, "Initial process list should not be empty"
    
    # Perform cleaning
    # Assuming standard interface defined in requirements/accepted behavior
    if hasattr(rig.c, 'clean_notebook'):
        rig.c.clean_notebook()
    
    # Get state after
    after = rig.c.process_list()
    
    # Verify behavior
    assert before != after, "Process list should change after cleaning"
    assert "LifeOS" in str(after), "LifeOS processes must persist after cleaning"
    
    # Clean up rig
    rig.close()
