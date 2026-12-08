"""V2 E18: why/example/objection reaches the job with what was really said, and partial progress is not lost."""
import pytest
from echo_sync.engine import UNASKED
from question_kit import ACCOUNT, LIVE_RULES, MATERIALS, answered, call, entry_of, job_text, plan, user_turn

SIDE_ANSWER = 'Потому что так учитывается стоимость материалов.'

def test_remark_reaches_job_and_preserves_partial_progress(call):
    """The job receives the remark, and the plan entry remains intact after the remark is answered."""
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    rig.pump(1.0)
    
    # Test an objection
    user_turn(rig, 'u1', 'Нет, я не согласен, это неправильно')
    
    # Verify remark reached the job
    assert 'неправильно' in job_text(rig, 1), f"Job didn't hear the objection. Got: {job_text(rig, 1)}"
    
    # Verify partial progress is not lost
    answered(rig, 1, SIDE_ANSWER)
    rig.pump(2.0)
    entry = entry_of(rig, 'материалов')
    
    # The requirement is that partial progress is not lost (not 'revised' or 'unasked')
    assert entry is not None, "Entry lost completely"
    assert entry.get('status') not in ('revised', UNASKED), f"Partial progress lost: {entry.get('status')}"
