"""V4 E95 (лид): the lead («Что такое X» -> «X —», the question's own words, no model) is a rule of the call, not a behavioural key.

Acceptance of the row: the key ``lead_cue`` is gone from the settings; the lead is cued at the cloud's final on the real ControlledMedia with NO key given; the
lead and the model's text are one answer (no word twice); a model that declines leaves no lead standing over the next question. Real controller (rig ``call`` of H3/H4)."""
import os
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import pytest                                                            # noqa: E402

from echo_sync import settings as ST                                     # noqa: E402
from test_h3_tempo import call                                           # noqa: E402,F401 - the fixture
from test_h4_ear_first import final, question                            # noqa: E402

EAR = 'когда началась первая мировая война'
FINAL = 'Когда началась Первая мировая война?'
LEAD = 'Первая мировая война началась'
NEXT_EAR = 'что такое инфляция'
NEXT_FINAL = 'Что такое инфляция?'


def test_the_key_lead_cue_is_gone_from_the_settings():
    assert 'lead_cue' not in ST.DEFAULTS, 'E95: lead_cue is still a behavioural key of settings.DEFAULTS'
    assert 'lead_cue' not in ST.resolve({'fast_text': 'on', 'lead_cue': 'on'}), 'E95: resolve() still knows lead_cue'


def test_the_lead_is_cued_at_the_final_with_no_key_given(call):
    rig = call(fast_text='on')
    question(rig, EAR)
    final(rig, 'u1', FINAL)
    assert rig.said() == [LEAD], f'E95: no key, no lead: {rig.said()}'
    rig.job_says(0, 'Первая мировая война началась 28 июля 1914 года.')
    rig.job_ends(0)
    rig.pump(0.5)
    chunks = list((rig.c.state() or {}).get('chunks') or [])
    assert chunks and chunks[0] == LEAD and not any(LEAD in chunk for chunk in chunks[1:]), f'E95: a word said twice: {chunks}'


def test_a_yes_no_question_gets_no_lead_with_no_key(call):
    rig = call(fast_text='on')
    question(rig, 'правда ли что земля круглая')
    final(rig, 'u1', 'Правда ли, что Земля круглая?')
    assert rig.said() == [], f'E95: a yes/no question got a lead: {rig.said()}'


def test_the_lead_is_taken_off_when_the_model_declines_and_a_new_question_comes(call):
    rig = call(fast_text='on')
    question(rig, EAR)
    final(rig, 'u1', FINAL)
    assert rig.said() == [LEAD], f'E95 precondition: the lead did not sound: {rig.said()}'
    rig.job_says(0, '—')
    rig.job_ends(0)
    rig.pump(1.0)
    question(rig, NEXT_EAR)
    final(rig, 'u2', NEXT_FINAL)
    rig.pump(0.5)
    state = rig.c.state() or {}
    assert LEAD not in str(state.get('answer') or ''), f'E95: the lead of the declined question stands as the answer of the next one: {state.get("answer")!r}'
    assert not any(LEAD in chunk for chunk in (state.get('chunks') or [])[1:]), f'E95: the old lead is in the plan again: {state.get("chunks")}'
