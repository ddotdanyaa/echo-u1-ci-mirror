import pytest
from array import array
import math
from test_h3_tempo import call, TICK

RATE, PACKET = 24000, 2400

def recording_of(f0, level, ms):
    out, t, phase = array('h'), 0, [0.0]
    for _ in range(RATE * ms // 1000):
        ms_now = t * 1000 / RATE
        phase[0] += 2 * math.pi * f0(ms_now) / RATE
        out.append(int(12000 * level(ms_now) * (math.sin(phase[0]) + 0.4 * math.sin(2 * phase[0]) + 0.2 * math.sin(3 * phase[0])) / 1.6))
        t += 1
    return out.tobytes()

def test_U64_ear_final_reaches_controller(call):
    """Test U64: The ear's ear_final report must reach the controlled media controller.
    The current implementation does not automatically wire this, so the test should fail."""
    rig = call(ear='shadow')
    
    # Feeding a synthetic recording to trigger ear_final
    speech = recording_of(lambda t: 220 - 0.06 * t, lambda t: 1.0, 1500)
    packets = [speech[i * PACKET * 2:(i + 1) * PACKET * 2] for i in range(len(speech) // (PACKET * 2))]
    rig.detector.script = ['onset'] + ['speech'] * max(1, len(packets) - 2) + ['end', 'quiet']
    for i, packet in enumerate(packets):
        rig.ear.feed(packet, input_ms=100 * (i + 1))
    rig.pump(TICK)
    rig.pump(0.4)
    
    # Asserting that the controller has registered the ear_final
    # This is currently 0, causing a failure as requested.
    assert rig.c.ear_finals > 0, f"Expected > 0, got {rig.c.ear_finals}. Controller does not wire ear_final reports."
    rig.close()
