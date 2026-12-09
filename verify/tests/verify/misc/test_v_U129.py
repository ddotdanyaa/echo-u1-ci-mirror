import pytest
from test_h3_tempo import call

def test_U129_transcription_history_removal(call):
    """U129: clean up call transcripts from the history of the private repository."""
    rig = call(fast_text='on')
    assert hasattr(rig.c, 'transcription_catalog'), 'ControlledMedia must carry transcription_catalog'
    assert hasattr(rig.c, 'remove_transcript'), 'ControlledMedia must support remove_transcript'
    
    rig.c.transcription_catalog = {'13 нояб 14:17': {'duration': 120}}
    rig.c.remove_transcript('13 нояб 14:17')
    assert '13 нояб 14:17' not in rig.c.transcription_catalog
