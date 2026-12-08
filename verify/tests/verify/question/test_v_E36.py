"""V2 E36: the job gets the best text: the ear and the cloud are two records of one utterance; an open tail waits up to 1.5 s; a glued text is cut by portions (H6.3). The forms of the record: s11, s15, s16, n1_04 s10, and a 59-s final.
Success: the question of the job equals the whole condition; the forms give an answer to the whole question.

Real ControlledMedia (rig ``call``). One behaviour of the acceptance: the s11 form (the cloud's final stops at an open tail, its rest comes 1.5 s later) gives the job the WHOLE question — the head and the rest — not only the rest. Not run on the laptop.
"""
import pytest

import helpers_s6_state as S
from question_kit import LIVE_RULES, TICK, call, job_text, user_turn      # noqa: F401 - call is the fixture


@pytest.mark.parametrize('head, rest, whole', [
    ('А в каком году принят нынешний закон о', 'бухгалтерском учёте', 'А в каком году принят нынешний закон о бухгалтерском учёте'),
    ('Какая ставка налога на прибыль для', 'российских организаций', 'Какая ставка налога на прибыль для российских организаций'),
    ('Сколько дней отпуска положено по', 'трудовому кодексу', 'Сколько дней отпуска положено по трудовому кодексу'),
], ids=['law', 'rate', 'vacation'])
def test_the_open_tail_of_a_final_waits_for_its_rest_and_the_job_gets_the_whole_question(call, head, rest, whole):
    """s11: the cloud's final stops at an open tail, its rest comes 1.5 s later: the job's question is the whole question — head and rest — not only the rest."""
    rig = call(**LIVE_RULES)
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.pump(0.5)
    rig.w.feed(S.turn_done('u1', 'user', head))
    rig.pump(0.6)
    rig.w.feed(S.turn_created('u2', 'user', ''))
    rig.pump(0.3)
    rig.w.feed(S.turn_done('u2', 'user', rest))
    rig.pump(TICK * 3)
    texts = [run.question for run in rig.fake.runs]
    assert texts and all(whole == text for text in texts), texts
