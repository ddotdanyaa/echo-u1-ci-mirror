"""V4 U80 (P2): an answer built on a found source names the date it was checked.
Acceptance: «в ответе про актуальный факт стоит дата проверки». The spoken answer must say «проверено …».
Real rig (call) and wire: the ear, the job's stream and the cloud's events are scripted; the controller and the wire are the product's."""

import pytest
import re

import helpers_s6_state as S
from answer_kit import call, TICK, WIDE, job_answers, texts


def test_an_answer_about_an_actual_fact_names_its_check_date(call):
    """Acceptance: an answer about an actual fact says when it was checked."""
    rig = call(**WIDE)
    rig.says('какой сейчас курс доллара', speech=1.5)
    rig.w.feed(S.turn_done('u1', 'user', 'Какой сейчас курс доллара?'))
    rig.pump(TICK)
    job_answers(rig, 0, 'Курс доллара — 90 рублей.')
    rig.pump(TICK * 3)
    spoken = ' '.join(texts(rig))
    assert re.search(r'проверено|по состоянию на|на дату проверки|актуально на', spoken, re.I), \
        f"U80: answer does not name its check date: {spoken}"
