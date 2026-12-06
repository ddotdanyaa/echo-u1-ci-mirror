"""ROW-E78.2.1: voice_owner.detect_voice_owner classifies a continuous interlocutor voice as INTERLOCUTOR."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def test_voice_owner_detection():
    from echo_sync import voice_owner

    assert voice_owner.detect_voice_owner(b"\x80" * 3200, []) == voice_owner.INTERLOCUTOR
