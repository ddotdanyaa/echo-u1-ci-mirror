from kind_a_kit import (LIVE_RULES, S18_ASK, JOB_TERM, heard, job_answers, mark, plan, said_to_the_room, sounded_since)
from test_h3_tempo import call

def test_a_remark_to_somebody_else_gets_no_sound(call):
    """n1_02 s18: The listener hears a remark to someone else. The system MUST NOT speak."""
    rig = call(**LIVE_RULES)
    
    # Pre-state: system is idle/waiting
    before = mark(rig)
    
    # Action: someone else speaks
    said_to_the_room(rig, 'x1', S18_ASK)
    rig.pump(0.5)
    
    # System should not trigger a job or sound for this
    # Check if any sound was made
    sounds = sounded_since(rig, before)
    assert not sounds, f"System made sound when it should be silent: {sounds}"
    
    # No job should be running that triggers a response
    after = mark(rig)
    assert after['runs'] == before['runs'], "A job was started for a remark to someone else"
    assert after['cues'] == before['cues'], "New cues were added"
