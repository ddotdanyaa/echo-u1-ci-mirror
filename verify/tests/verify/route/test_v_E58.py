"""V6 E58 (rewrite 2): the ear's sum waits for the cloud's final — the owner's rule, no profile key needed.
The old test fed the cloud's final straight away; this one drives the REAL order of events the acceptance names: the ear hears «пять на пять» first (a partial, the recogniser's text before the final), the cloud's open turn and then its final say the same words, and the answer by code comes within 0.8 s of the final. The ear alone cues no figure (the sceptic ``_ear_sum``); the final's agreement is what lets it through."""
import helpers_s6_state as S
from route_kit import TICK, call                       # noqa: F401 - call is the fixture
from test_h4_ear_first import final, speaks

FIVE = 'Двадцать пять.'


def test_the_ears_sum_waits_for_the_clouds_final_and_is_answered_by_code_within_0_8s(call):
    rig = call(fast_text='on')
    speaks(rig, 'пять на пять', turn='u1', announced=1.0, speech=1.5)
    assert rig.said() == [], 'the ear alone cued a figure before the final'
    rig.pump(0.9)
    assert rig.said() == [], 'the ear still cued no figure on its silence'
    began = rig.w.clock.now()
    final(rig, 'u1', 'Сколько будет пять умножить на пять?')
    said = rig.said()
    assert said == [FIVE], f'the sum was not answered by code: {said}'
    assert rig.c.local_answer, 'the answer did not come from the device'
    assert not rig.fake.runs, 'the job was asked'
    assert rig.cues()[0].t - began <= 0.8, 'the answer by code: within 0.8 s of the final'
