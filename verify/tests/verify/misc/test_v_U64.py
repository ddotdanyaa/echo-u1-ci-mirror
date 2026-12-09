import pytest
from echo_sync.controlled_media import ControlledMedia
from echo_sync.ear_shadow import ShadowEar

def test_v_U64_prosody_recorded_in_controller_journal():
    """Verify that ear_final events (with prosody) are recorded in the controller journal."""
    controller = ControlledMedia()
    # The controller should record prosody data for voice analysis when ear_final occurs.
    # On the current code, this is not wired, so ear_finals count should be 0.
    
    # Check that the attribute we expect does not exist or is 0.
    # The fix will involve adding note_ear_final to ControlledMedia.
    
    assert getattr(controller, 'ear_finals', 0) > 0, "Controller should count ear_final events with prosody"

if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__]))
