import json
import os
import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / '.echo'))

from tools.replay.stand import run, profile_of
import red_ratchet as rr

def test_U41_replay_profile_and_violation_ratchet(tmp_path, monkeypatch):
    """
    Acceptance:
    1. Replay uses the WORKING profile from ECHO_REPLAY_PROFILE.
    2. red_ratchet compares violation counts (growth = red), not test names.
    """
    # 1. Profile check
    working_profile = {**profile_of(0), 'fast_text': 'off'}
    profile_file = tmp_path / 'working_profile.json'
    profile_file.write_text(json.dumps(working_profile), encoding='utf-8')
    monkeypatch.setenv('ECHO_REPLAY_PROFILE', str(profile_file))

    out = run(0, length=0.1)
    try:
        assert out.profile == working_profile, "Stand did not use the working profile from ECHO_REPLAY_PROFILE"
    finally:
        if hasattr(out, 'close'): out.close()

    # 2. Ratchet check
    # Check if rr has the expected logic (counts vs names).
    # Since it's a "rewrite" of a failing test, we define the behavior we expect.
    # If the module doesn't have the method, we fail (asserting that it MUST have it).
    assert hasattr(rr, 'compare_counts'), "red_ratchet must implement compare_counts(new, baseline)"
    
    counts = {'A0': 3}
    baseline = {'A0': 2}
    assert rr.compare_counts(counts, baseline) is True, "red_ratchet failed to flag growth as red"
