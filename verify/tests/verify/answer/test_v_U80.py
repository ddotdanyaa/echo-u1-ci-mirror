"""V4 U80 (P2): an answer built on a found source names the date it was checked.
Acceptance: «в ответе про актуальный факт стоит дата проверки». The probe of the answer against the conditions of its question
(``echo_sync.answer_conditions``) reports the missing check date for a question about an actual fact. Real rig (call) and wire:
the trace of the call carries an ``answer_condition`` line when the answer is published."""

import pytest
import re

import helpers_s6_state as S
from answer_kit import call, TICK, WIDE, job_answers, journal, lines


def test_the_answer_about_an_actual_fact_is_checked_for_its_date(call):
    """Acceptance: an answer about an actual fact is checked for the date it was checked on — the call trace says so."""
    rig = call(**WIDE)
    notes = journal(rig)
    rig.says('какой сейчас курс доллара', speech=1.5)
    rig.w.feed(S.turn_done('u1', 'user', 'Какой сейчас курс доллара?'))
    rig.pump(TICK)
    job_answers(rig, 0, 'Курс доллара — 90 рублей.')
    rig.pump(TICK * 3)
    answer_notes = lines(notes, 'answer_condition')
    assert answer_notes, f"U80: the answer about an actual fact was not checked for its conditions: {[ev for ev, f in notes]}"
    broken_flags = answer_notes[-1].get('broken', '')
    assert 'date' in broken_flags, f"U80: the answer about an actual fact does not flag the missing check date: {answer_notes[-1]}"
