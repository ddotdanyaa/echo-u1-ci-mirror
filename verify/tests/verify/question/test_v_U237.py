import pytest
from question_kit import ACCOUNT, LIVE_RULES, MATERIALS, call, job_text, plan, user_turn

INTERRUPTIONS = ['Нет, не так', 'Нет, это неправильно']

@pytest.mark.parametrize('said', INTERRUPTIONS)
def test_interruption_reaches_job_and_halts(call, said):
    rig = call(**LIVE_RULES)
    plan(rig, asked=ACCOUNT, answer=MATERIALS)
    initial_chunk = rig.c.state().get('chunk_index')
    rig.pump(1.0)
    user_turn(rig, 'u1', said)
    
    # Verify the objection reached the job context
    input_text = job_text(rig, 1)
    assert said in input_text, f"Expected {said!r} in job input, got {input_text!r}"
    
    # Verify the cursor did not advance
    assert rig.c.state().get('chunk_index') == initial_chunk, "Cursor advanced after interruption"
