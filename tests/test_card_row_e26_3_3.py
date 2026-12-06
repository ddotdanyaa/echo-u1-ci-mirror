"""ROW-E26.3.3: Conduit returns a Haiku reply without voice in manual control mode."""

from unittest.mock import patch

import pytest


def test_E26_conduit_haiku_without_voice(tmp_path, monkeypatch):
    """control_mode='manual': conduit_manual_reply('привет') with voice_input=None
    returns a non-empty Haiku reply and does not call TTS."""
    from echo_sync import controlled_media

    settings = controlled_media.Settings(control_mode='manual')

    conduit = controlled_media.Conduit.for_call(settings, controller=None)

    with patch('echo_sync.controlled_media.voice_input', None), \
         patch('echo_sync.controlled_media.tts_mock') as tts_mock:
        reply = conduit.conduit_manual_reply('привет')

    assert reply
    assert 'haiku' in reply.lower()
    assert tts_mock.call_count == 0
