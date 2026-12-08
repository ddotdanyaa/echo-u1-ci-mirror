import pytest
from test_repeat_cases import ASK, P1, P2, P3, rig_of
from test_h3_tempo import call

def run(rig, duration):
    for _ in range(int(duration / 0.1)):
        rig.pump(0.1)

def test_r2_lost_input_does_not_repeat_cue_blindly(call):
    # R2 Acceptance: "При потерянном входе (без пакетов) ряд одной подсказки <= 2"
    rig = rig_of(call, max_auto_repeats=4)
    rig.asks('u1', ASK, 0, f'{P1} {P2} {P3}')
    
    # Simulate lost input by not sending any microphone packets
    run(rig, 30.0)
    
    said = rig.said()
    # P1 is the first cue, so total occurrences should be <= 2
    assert said.count(P1) <= 2, f"Cue repeated too many times: {said}"
