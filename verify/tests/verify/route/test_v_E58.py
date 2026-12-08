"""V6 E58 (rewrite): a plain sum is answered by code, without the model, within 0.8 s of the cloud's final — the owner's rule, no profile key needed.
The old test checked settings internals and inspect.getsource; this one drives the real ControlledMedia through the rig ``call`` and checks the behaviour the acceptance names: «пять умножить на пять» answered at once, the job not asked."""
import helpers_s6_state as S
from route_kit import TICK, call                       # noqa: F401 - call is the fixture
from test_h4_ear_first import final

FIVE = 'Двадцать пять.'


def test_a_plain_sum_is_answered_by_code_within_0_8s_of_the_final(call):
    rig = call(fast_text='on')
    rig.w.feed(S.turn_created('u1', 'user', ''))
    began = rig.w.clock.now()
    final(rig, 'u1', 'Сколько будет пять умножить на пять?')
    said = rig.said()
    assert said == [FIVE], f'the sum was not answered by code: {said}'
    assert rig.c.local_answer, 'the answer did not come from the device'
    assert not rig.fake.runs, 'the job was asked'
    assert rig.cues()[0].t - began <= 0.8, 'the answer by code: within 0.8 s of the final'
