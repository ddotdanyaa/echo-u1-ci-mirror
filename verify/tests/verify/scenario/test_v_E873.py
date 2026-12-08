from scenario_kit import (call, LIVE_RULES, user_turn, started, QUIZ_Q, QUIZ_2)

def test_the_next_question_gets_its_own_job(call):
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    assert started(rig, 0), 'the first quiz question got no job'
    
    # a second quiz question arrives while the first job is alive
    user_turn(rig, 'u2', QUIZ_2)
    
    # Acceptance: the next question gets a job of its own
    assert started(rig, 1), 'the next question got no job of its own'
    
    # and the old job is cut off
    assert rig.fake.run(0).cancelled.is_set(), 'the old job was not cancelled'
