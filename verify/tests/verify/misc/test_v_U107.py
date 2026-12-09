import pytest
from echo_sync import reserve_text as RT
from test_h3_tempo import call, TICK
from test_h7 import journal

def test_u107_get_usage_growth(call):
    """Acceptance: get_usage reports token usage and it grows after a real call."""
    # Check existence to avoid AttributeError
    assert hasattr(RT, 'get_usage'), "U107: reserve_text must have get_usage"
    
    before_usage = RT.get_usage()
    assert isinstance(before_usage, dict), f"U107: get_usage must return a dict, got {type(before_usage)}"
    
    # Drive the call
    rig = call(fast_text='on', reserve_text='on', tempo='ear')
    rig.says('в каком году было крещение руси', speech=2.0)
    rig.pump(TICK * 10)
    
    after_usage = RT.get_usage()
    assert isinstance(after_usage, dict), f"U107: get_usage must return a dict, got {type(after_usage)}"
    
    # Check growth
    total_before = before_usage.get('input_tokens', 0) + before_usage.get('output_tokens', 0)
    total_after = after_usage.get('input_tokens', 0) + after_usage.get('output_tokens', 0)
    assert total_after > total_before, f"U107: usage must grow after call (before={total_before}, after={total_after})"

def test_u107_quota_journaling(call):
    """Acceptance: the journal records quota steps «квота: ступень N» as the minute is consumed."""
    rig = call(fast_text='on', reserve_text='on', tempo='ear')
    notes = journal(rig)
    rig.says('в каком году было крещение руси', speech=2.0)
    rig.pump(TICK * 15)
    
    quota_events = [f for ev, f in notes if ev == 'quota']
    assert len(quota_events) > 0, "U107: journal should record 'quota' events during consumption"
    
    # Check for specific steps if possible, but at least check if 'step' is present
    steps = [f.get('step') for f in quota_events if isinstance(f, dict)]
    assert any(s in [70, 85, 95] for s in steps), f"U107: quota steps 70/85/95 not found in journal, got {steps}"

def test_u107_quota_rule_constants():
    """Acceptance: the 70/85/95 % rule is carried as numbers the code reads."""
    assert hasattr(RT, 'QUOTA_STEPS'), "U107: reserve_text must have QUOTA_STEPS constant"
    steps = RT.QUOTA_STEPS
    assert isinstance(steps, (list, tuple)), f"U107: QUOTA_STEPS must be a list/tuple, got {type(steps)}"
    assert [70, 85, 95] == list(steps[:3]), f"U107: first three quota steps must be 70, 85, 95, got {list(steps[:3])}"
