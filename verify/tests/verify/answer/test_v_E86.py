"""E86 (H8, WAVE6 item 11, WAVE10 item 4): sound without the cloud's final when the ear's text and the STABLE piece of the cloud's open turn agree on every number, «не» and role. The flag is off: the rule is the default, the key is gone.

The ear's number is wrong in 2-20 %, its «не» lost in 5-15 % (14_EAR_N2): a disagreement on a number between the ear and the cloud's stable piece cuts the ear's answer (late correction), no false sound.
"""
import helpers_s6_state as S
from answer_kit import call, texts, TICK      # noqa: F401

EAR_17 = 'семнадцатая статья налогового кодекса'
CLOUD_18 = 'восемнадцатая статья налогового кодекса'
HEAD = 'Статья 17 Налогового кодекса —'

def stable_piece(rig, text):
    """The cloud's open turn grows a stable piece (two deltas agree) without a final."""
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.w.feed(S.turn_delta('u1', text, 1))
    rig.pump(0.3)
    rig.w.feed(S.turn_delta('u1', '', 2))
    rig.pump(0.3)

def test_a_disagreement_on_a_number_cuts_the_ear_answer(call):
    rig = call(fast_text='on', prepare_wide='on', ear_release='on')
    rig.says(EAR_17, speech=1.4)
    stable_piece(rig, CLOUD_18)
    rig.pump(1.5)
    assert HEAD not in texts(rig), f'The ear\'s answer 17 sounded even though the cloud said 18: {texts(rig)}'
