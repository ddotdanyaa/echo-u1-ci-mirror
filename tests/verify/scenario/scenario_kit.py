"""V2 kit of ``tests/verify/scenario``: what the guard tests of the family «scenario» (quiz, paper, a call that changes its scene) share.

Nothing here decides anything. It drives the REAL ControlledMedia through the REAL NativeMediaSocket, ShadowEar and FastText channel of the rig ``call`` of ``test_h3_tempo`` (the speech detector, the recognizer's worker,
the cloud's events and the job's stream are scripted; the clock is the world's). No number here is a measurement of a call, a laptop or a phone.
"""
import os
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
for _path in (_TESTS, os.path.dirname(_TESTS)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

import helpers_s6_state as S                                              # noqa: E402,F401
from echo_sync import fast_text as FT                                     # noqa: E402,F401
from echo_sync.classifier import waiting_portion                          # noqa: E402,F401
from echo_sync.portioner import portions                                  # noqa: E402,F401
from echo_sync.settings import CALL_SETTINGS                              # noqa: E402,F401
from test_h3_tempo import GRID, TICK, call                                # noqa: E402,F401 - call is the fixture of the directory
from test_h5_live import LIVE                                             # noqa: E402,F401
from test_h6 import PRICE, MARGIN, SPEECH, job_declines, repeats_current, said_final, speech              # noqa: E402,F401

LIVE_RULES = dict(LIVE)                                                   # the profile of the working call as the other tests of the verify families build it

# a quiz question with its four options, read aloud as one turn; the right option is B
QUIZ_Q = 'Какая ставка налога на прибыль организаций в России. Вариант А десять процентов. Вариант Б двадцать процентов. Вариант В тридцать процентов. Вариант Г пятнадцать процентов'
QUIZ_HINT = 'Б, двадцать процентов.'
QUIZ_OPTIONS_AGAIN = 'Вариант А десять процентов. Вариант Б двадцать процентов. Вариант В тридцать процентов. Вариант Г пятнадцать процентов'
QUIZ_2 = 'Сколько месяцев в квартале. Вариант А два. Вариант Б три. Вариант В четыре. Вариант Г шесть'
QUIZ_2_HINT = 'Б, три месяца.'

# a question read off a sheet of paper in the speaker's own voice
PAPER_Q = 'Дайте определение понятию страховой риск'
PAPER_A = 'Страховой риск — это возможное событие, от которого страхуют. Оно случайно и не зависит от воли сторон. Его последствия оценивают в деньгах.'


def user_turn(rig, uid, text, wait=0.5):
    """The cloud's user turn: its start, ``wait`` seconds, its final. Returns the clock of the final."""
    rig.w.feed(S.turn_created(uid, 'user', ''))
    rig.pump(wait)
    rig.w.feed(S.turn_done(uid, 'user', text))
    final = rig.w.clock.t
    rig.pump(TICK * 2)
    return final


def job_input(rig, n):
    return rig.fake.run(n).question


def answered(rig, n, text):
    rig.job_says(n, text)
    rig.job_ends(n)
    rig.pump(TICK * 2)


def started(rig, n, within=2.0):
    """The job number ``n`` was asked of the channel (its thread may take a moment)."""
    from helpers_fast_fake import until
    return until(lambda: len(rig.fake.runs) > n, within)


def chunks(rig):
    return list((rig.c.state() or {}).get('chunks') or [])
