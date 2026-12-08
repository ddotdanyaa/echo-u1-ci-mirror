import helpers_s6_state as S
from answer_kit import call, texts      # noqa: F401
from test_repeat_cases import rig_of

EAR_17 = 'семнадцатая статья налогового кодекса'
OTHER = 'восемнадцатая статья налогового кодекса'
HEAD = 'Статья 17 Налогового кодекса —'

def stable_piece(rig, text):
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.w.feed(S.turn_delta('u1', text, 1))
    rig.pump(0.3)
    rig.w.feed(S.turn_delta('u1', '', 2))
    rig.pump(0.3)

def test_disagreement_cuts_the_answer(call):
    rig = rig_of(call, two_witnesses='on')
    rig.says(EAR_17, speech=1.4)
    stable_piece(rig, OTHER)
    rig.pump(1.5)
    # The ear's answer should NOT sound (it's cut).
    # Currently it DOES sound (in the old test result).
    assert HEAD not in texts(rig), f'The ear\'s answer 17 sounded even though the cloud said 18: {texts(rig)}'
