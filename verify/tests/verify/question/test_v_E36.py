"""V2 E36: the job gets the best text — the ear and the cloud are two records of one utterance; an open tail waits up to 1.5 s; a glued text is cut by portions (H6.3). The forms of the record: s11, s15, s16, n1_04 s10, and a 59-s final.
Success: the question of the job equals the whole condition; the forms give an answer to the whole question.

One behaviour of the acceptance, the s11 form (the cloud's final stops at an open tail, its rest comes 1.5 s later): the open tail does NOT open a job on the head alone inside the 1.5 s wait, and when the rest comes in time the job is asked the WHOLE question — head and rest — not only the rest. Real ControlledMedia (rig ``call``). Not run on the laptop.
"""
import pytest

import helpers_s6_state as S
from question_kit import LIVE_RULES, TICK, call, job_text      # noqa: F401 - call is the fixture

HEAD = 'А в каком году принят нынешний закон о'
REST = 'бухгалтерском учёте'
HEAD_BODY = 'в каком году принят нынешний закон о'      # what the classifier keeps of the head (the leading «А» is a filler)


def test_the_open_tail_of_a_final_waits_for_its_rest_and_the_job_gets_the_whole_question(call):
    """s11: the cloud's final stops at an open tail, its rest comes 1.5 s later. The open tail holds the question for up to 1.5 s (no job is asked the head alone inside the wait), and the rest that comes in time is glued: the job's question is the WHOLE question — head and rest — not only the rest."""
    rig = call(**LIVE_RULES)
    rig.w.feed(S.turn_created('u1', 'user', ''))
    rig.pump(0.5)
    rig.w.feed(S.turn_done('u1', 'user', HEAD))
    rig.pump(0.6)
    # the open tail must not have fired a job on the head alone inside the 1.5 s wait
    assert not rig.fake.runs, f'the open tail did not wait: a job was asked on the head alone {[run.question for run in rig.fake.runs]}'
    rig.w.feed(S.turn_created('u2', 'user', ''))
    rig.pump(0.3)
    rig.w.feed(S.turn_done('u2', 'user', REST))
    rig.pump(TICK * 3)
    texts = [run.question for run in rig.fake.runs]
    assert texts, 'no job was asked for the whole question'
    asked = texts[-1]
    assert asked, f'the job got an empty question: {texts}'
    assert asked.endswith(REST), f'the job lost the rest of the question: {asked!r}'
    assert HEAD_BODY in asked and asked != REST, f'the job question is not the whole condition (head + rest): {asked!r}'
