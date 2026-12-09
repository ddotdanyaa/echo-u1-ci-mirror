"""V U107 (BACKLOG_ECHO.md:1765): Codex spend during a call — measure and reduce.

Acceptance: as the quota window is consumed, the call journal records the steps
«квота: ступень N» for 70, 85, 95.

Drives the REAL ControlledMedia through the ``call`` rig of test_h3_tempo and the
``journal`` of test_h7 (the real ear, the real chain, the real wire on the world's clock).

Red now: reserve_text.py only rests a road after a quota refusal (PRIMARY_QUOTA_REST_S);
it never records the 70/85/95 steps in the call journal, so the journal stays empty.
"""
import pytest
from test_h3_tempo import call, TICK
from test_h7 import journal


def test_u107_quota_steps_recorded_in_journal(call):
    """Acceptance: the call journal records «квота: ступень N» (70/85/95) as the quota window is consumed."""
    rig = call(fast_text='on', reserve_text='on', tempo='ear')
    notes = journal(rig)
    rig.says('в каком году было крещение руси', speech=2.0)
    rig.pump(TICK * 30)

    steps = [f.get('step') for ev, f in notes if ev == 'quota' and isinstance(f, dict) and f.get('step') in (70, 85, 95)]
    assert steps, f"U107: no quota steps (70/85/95) recorded in the call journal; events: {notes!r}"
    rig.close()
