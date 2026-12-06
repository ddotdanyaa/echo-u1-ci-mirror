"""ROW-E26.2.2.1: on_call_end teardown sequence.

Red before the code change (ControlledMedia has no on_call_end that performs
the four documented effects), green after the code change adds it.
"""
import pytest


def test_on_call_end_stops_playback_cancels_response_clears_input_and_clears_plan(tmp_path, monkeypatch):
    """Stub the four teardown effects, invoke on_call_end() through the real
    project host (echo_sync.controlled_media.ControlledMedia) and assert each
    effect happened exactly once in the documented order."""
    from echo_sync.controlled_media import ControlledMedia

    order = []

    def stop_all_playback():
        order.append('stop_all_playback')

    def emit(event):
        def _emit(payload=None):
            order.append(event)
        return _emit

    class FakeScheduler:
        def clear_pending(self):
            order.append('plan_scheduler.clear_pending')

    class FakeMedia(ControlledMedia):
        def __init__(self):
            self.plan_scheduler = FakeScheduler()

    media = FakeMedia()
    media.stop_all_playback = stop_all_playback
    media.emit = emit

    media.on_call_end()

    assert order == [
        'stop_all_playback',
        'response.cancel',
        'input_audio_buffer.clear',
        'plan_scheduler.clear_pending',
    ]
    assert order.count('stop_all_playback') == 1
    assert order.count('response.cancel') == 1
    assert order.count('input_audio_buffer.clear') == 1
    assert order.count('plan_scheduler.clear_pending') == 1
