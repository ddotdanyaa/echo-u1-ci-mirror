import pytest
from echo_sync.controlled_media import ControlledMedia

def test_watchdog_status_running():
    """Acceptance: «сторож жив (U1-Echo-Upstream-Watchdog Running)» — verify that the
    system reports the network watchdog as Running."""
    
    # We use a standard way to get ControlledMedia state
    cm = ControlledMedia()
    state = cm.state() or {}
    
    # The requirement is that the watchdog status should be 'Running'.
    # Current behavior is 'мёртвый' or missing.
    watchdog_status = state.get('watchdog', 'unknown')
    
    assert watchdog_status == 'Running', f"Watchdog is not Running, found status: {watchdog_status}"
