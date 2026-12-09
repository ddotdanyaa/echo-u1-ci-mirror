import sys
from pathlib import Path
import pytest

import scripts.snapshot_agents as SA

def test_the_snapshot_reports_the_watchdog_as_running_not_dead(tmp_path, monkeypatch):
    """Acceptance: «сторож жив (U1-Echo-Upstream-Watchdog Running)» — the real ``scripts.snapshot_agents`` must report the
    u1-echo-* schedulers as Running, not «мёртвый». The script writes a snapshot file; the test reads it back."""
    
    # Create a temporary directory for the snapshot output
    out_dir = tmp_path / 'cloud_context'
    out_dir.mkdir()
    
    # Mock CLOUD_CONTEXT to point to our temporary directory
    monkeypatch.setattr(SA, 'CLOUD_CONTEXT', out_dir)
    
    # Run the snapshot generation
    SA.main()

    # Find the generated snapshot file
    files = sorted(out_dir.glob('agents_snapshot_*'))
    assert files, 'snapshot_agents wrote no snapshot file'
    
    text = files[-1].read_text(encoding='utf-8')
    
    # Assertions based on the acceptance criteria
    assert 'u1-echo-day-resume' in text, 'the snapshot does not name the u1-echo-day-resume scheduler'
    assert 'u1-echo-night-resume' in text, 'the snapshot does not name the u1-echo-night-resume scheduler'
    
    # The current code is expected to have 'мёртвый'. We assert 'Running' to make the test RED.
    assert 'Running' in text, f'U174: the snapshot does not report the watchdog as Running. Found: {text[:500]}'
    assert 'мёртвый' not in text, 'U174: the snapshot still reports the watchdog schedulers as «мёртвый»'

