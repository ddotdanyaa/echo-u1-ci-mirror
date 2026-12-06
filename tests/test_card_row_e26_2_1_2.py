"""ROW-E26.2.1.2: the server-side response.cancel / input_audio_buffer.clear handler routes to
_speech_began and cut_audio_output, independent of the microphone path.

Red before the code change: the handler does not exist yet (or does not call _speech_began /
cut_audio_output). Green after: a silent-mic interrupt stops playback, _speech_began fired,
and the microphone path was never read.
"""

import types

import pytest


def test_interrupt_cuts_sound_without_microphone(tmp_path, monkeypatch):
    """A cancel/clear event with a silent mic stops playback via _speech_began + cut_audio_output,
    and the handler never consults the microphone path."""
    import echo_sync.controlled_media as cm

    calls = []

    def fake_speech_began(*args, **kwargs):
        calls.append("speech_began")

    def fake_cut_audio_output(*args, **kwargs):
        calls.append("cut_audio_output")

    monkeypatch.setattr(cm, "_speech_began", fake_speech_began, raising=False)
    monkeypatch.setattr(cm, "cut_audio_output", fake_cut_audio_output, raising=False)

    # A microphone whose read attempt would fail loudly: the handler must never touch it.
    class LoudMic:
        def read(self, *args, **kwargs):
            raise AssertionError("microphone path must not be consulted")

    handler = getattr(cm, "on_cancel_or_clear", None)
    assert handler is not None, "on_cancel_or_clear handler must exist on the server-side module"

    event = types.SimpleNamespace(kind="response.cancel", mic=LoudMic())
    handler(event)

    assert "speech_began" in calls, "_speech_began must be invoked for a cancel/clear event"
    assert "cut_audio_output" in calls, "cut_audio_output must be invoked so playback stops"
    assert calls.index("speech_began") < calls.index("cut_audio_output"), (
        "_speech_began must run before cut_audio_output"
    )

    # The same handler signature works for the button source too.
    button_event = types.SimpleNamespace(kind="input_audio_buffer.clear", mic=LoudMic())
    handler(button_event)
    assert calls.count("speech_began") >= 2 and calls.count("cut_audio_output") >= 2
