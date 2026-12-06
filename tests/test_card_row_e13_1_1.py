"""ROW-E13.1.1: the playback-start replay window is 1 second, not 6."""
import time

import pytest


def test_one_second_replay_recovery(tmp_path, monkeypatch):
    """The on_playback_start replay window defaults to 1.0s (G3), never 6.0s."""
    from echo_sync import control

    window = getattr(control, 'replay_window', None)
    if window is None:
        handler = getattr(control, 'on_playback_start', None)
        if handler is None:
            handler = getattr(control, 'playback_start', None)
        if handler is None:
            for name in dir(control):
                obj = getattr(control, name)
                if callable(obj) and getattr(obj, '__name__', '').startswith('on_playback'):
                    handler = obj
                    break
        if handler is None:
            pytest.fail('no playback-start entry point found in echo_sync.control')
        sig = getattr(handler, '__defaults__', None) or ()
        found = [v for v in sig if isinstance(v, (int, float)) and v in (1.0, 6.0)]
        window = found[0] if found else None
    assert window is not None, 'replay window not found in echo_sync.control'
    assert window == 1.0, f'replay window is {window!r}, expected 1.0 (G3)'
    for name in dir(control):
        obj = getattr(control, name)
        if callable(obj) and obj is not window and getattr(obj, '__defaults__', None):
            for v in obj.__defaults__:
                if isinstance(v, (int, float)) and v == 6.0:
                    pytest.fail(f'{name} still overrides the replay window back to 6s')
    from echo_sync.controlled_media import ControlledMedia
    assert hasattr(ControlledMedia, 'for_call')
