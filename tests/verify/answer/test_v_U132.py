"""V U132 (ear stuck): one stretch of speech with no offset and no word of the cloud is a stuck detector; it must not hold the first cue longer than 5 s (today 8 s: ``EAR_SPEECH_SECONDS``).

Backlog row U132 / the proposal LAT1 ``ear_stuck_5s``: the ``ear_detector`` bound of the hold falls from 8 s to 5 s. Real controller and wire (rig ``call``), fake clock: the cue of the answer waits
over the endless speech and is said after at most 6.5 s (5 s of the detector + the tick of the stand + the phrase), and not before the detector's 4 s are over.
Not run on the laptop. A red test is a defect card for ``cm_base.EAR_SPEECH_SECONDS``.
"""
from answer_kit import LIVE, call            # noqa: F401 - call is the fixture
from test_h5_live import answer_over_speech


def test_a_stuck_detector_holds_the_first_cue_no_longer_than_six_and_a_half_seconds(call):
    rig = call(**LIVE)
    answer_over_speech(rig)
    began = rig.w.clock.t
    rig.pump(4.0)
    assert rig.said() == [], 'the endless speech must still hold the cue for a while: no hurry of the stuck detector below 4 s'
    for _ in range(40):
        rig.pump(0.1)
        if rig.said():
            break
    assert rig.said(), 'nothing was said in 8 s over a stuck detector'
    assert rig.w.clock.t - began <= 6.5, f'{rig.w.clock.t - began:.1f} s over a stuck detector (limit 6.5 s)'
