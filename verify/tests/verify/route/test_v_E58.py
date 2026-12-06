"""V6 E58: «a plain sum is answered by code, without the model, within 0.8 s of the cloud's final» (the owner's call of 4 Nov 20:34: «Пять умножить на пять»).
The decision of the coordinator (06 Dec, P2: how the neighbouring mechanics already work): arithmetic by code is the OWNER'S RULE, not a profile switch: the key ``quick_math`` leaves
``settings.DEFAULTS`` and the host (``controlled_host``) no longer reads it; ``ControlledMedia.quick_math`` is True of itself. Early search (``EarlyLookup``, B9) stays as it is: only by a measurement.
Drives the REAL ControlledMedia through the rig ``call`` (no profile key given at all). Not a measurement of a call, a laptop or a phone: the clock is the world's."""
import inspect

import helpers_s6_state as S
from echo_sync import controlled_host, settings
from echo_sync.controlled_media import ControlledMedia
from route_kit import call                       # noqa: F401 - call is the fixture
from test_h4_ear_first import final

FIVE = 'Двадцать пять.'


def test_the_key_is_gone_arithmetic_is_the_rule_of_the_owner():
    assert 'quick_math' not in settings.DEFAULTS
    assert 'quick_math' not in settings.resolve({})
    assert "['quick_math']" not in inspect.getsource(controlled_host).replace(' ', '')
    assert ControlledMedia.quick_math is True


def test_a_sum_is_a_hit_of_the_base_with_no_setting_given(call):
    rig = call(fast_text='on')
    assert rig.c.quick_math is True
    assert rig.c._reference('пять на пять') == FIVE and rig.c._reference('Сколько будет пять умножить на пять?') == FIVE
    assert rig.c._reference('счёт 60 на 90') is None and rig.c._reference('налог на прибыль 20 процентов') is None


def test_a_final_with_a_sum_is_answered_at_once_and_the_job_is_not_asked(call):
    rig = call(fast_text='on')
    rig.w.feed(S.turn_created('u1', 'user', ''))
    began = rig.w.clock.now()
    final(rig, 'u1', 'Сколько будет пять умножить на пять?')
    assert rig.said() == [FIVE] and rig.c.local_answer and not rig.fake.runs, 'the job was not asked'
    assert rig.cues()[0].t - began <= 0.8, 'the answer by code: within 0.8 s of the final'
