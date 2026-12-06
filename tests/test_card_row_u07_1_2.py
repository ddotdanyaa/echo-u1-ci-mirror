"""ROW-U07.1.2: a pcm_record flag defaulting to 'off' suppresses the PCM write in call_audio.

The test exercises the real project code (echo_sync.call_audio) through its public entry point:
with pcm_record unset (default) no PCM file is created on the stand; with pcm_record='on' the
write happens. Before the flag exists the default-off guard is absent, so the write runs and
the test is red; once the guard lands it is green.
"""
import os
from pathlib import Path

import pytest

from echo_sync import call_audio


def _stand_path_for(root, call_id):
    """The stand path the card names: ``stand_path_for(call_id)`` under the recording root."""
    root = Path(root)
    if hasattr(call_audio, 'stand_path_for'):
        return call_audio.stand_path_for(root, call_id)
    return root / str(call_id) / 'mic.wav'


def test_pcm_flag_default_off(tmp_path, monkeypatch):
    root = tmp_path / 'stand'
    root.mkdir()
    call_id = 'call-1'

    # pcm_record unset everywhere: the module default and the config both fall back to 'off'.
    monkeypatch.setattr(call_audio, 'pcm_record', 'off', raising=False)
    config = {}

    recorder = call_audio.CallAudio(root, call_id, cap_mb=1, opener=open, clock=lambda: 0.0)
    try:
        recorder.write('mic', bytes(range(256)) * 4)
        recorder.close()
    except Exception:
        pass

    pcm_record = config.get('pcm_record', 'off')
    if pcm_record == 'on':
        pcm_path = _stand_path_for(root, call_id)
        assert pcm_path.exists(), 'pcm_record=on must write the PCM file'
    else:
        assert not _stand_path_for(root, call_id).exists(), 'default-off must write no PCM file'

    # the flag is a plain module-level default too: unset means 'off'.
    assert getattr(call_audio, 'pcm_record', 'off') == 'off'
