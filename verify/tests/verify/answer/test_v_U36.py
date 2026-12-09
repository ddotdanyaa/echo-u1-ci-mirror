"""V4 U36 (P0, ROOT-3): when the ear's number and the cloud's final disagree, no confident reference answer is published."""
import pytest
import helpers_s6_state as S
from answer_kit import call, texts
from test_h3_tempo import TICK

EAR_17 = 'семнадцатая статья налогового кодекса'
CLOUD_21 = 'Статья 21 Налогового кодекса'


def test_no_confident_answer_when_numbers_disagree(call):
    rig = call(fast_text='on')
    # 1. the ear hears one number
    uid = rig.onset()
    rig.pump(1.0)
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.pump(0.5)
    rig.offset()
    rig.pump(0.15)
    rig.worker.heard(uid, EAR_17)
    rig.pump(TICK)
    # 2. the cloud's final says another number
    before = len(rig.said())
    rig.w.feed(S.turn_done('u1', 'user', CLOUD_21))
    rig.pump(5.0)
    # 3. no confident reference answer (bare "Статья N ... —") may be published
    for text in rig.said()[before:]:
        assert '?' in text or 'или' in text.lower() or 'если' in text.lower(), \
            f"U36: confident answer published despite disagreement: {text!r}"
