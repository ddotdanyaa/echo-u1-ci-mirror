"""V4 U134 (P0): the fast first answer and the full answer in parallel inside the one engine, no second controller.

Backlog acceptance (U134, open, 06.12 13:05): a replay with ControlledMedia, first portion <= 1 s in >= 80 % of questions;
the full answer continues from the same cursor; the question is not repeated.
Drives the real ControlledMedia through the rig ``call`` (test_h3_tempo) on the world's virtual clock.
"""
import pytest

from portion_kit import LIVE_RULES, call, rig_of, utter    # noqa: F402 - call is the fixture of the directory
from test_h3_tempo import TICK                             # noqa: E402,F401
import helpers_s6_state as S                               # noqa: E402


QUESTIONS = [('Что такое инерция', 'Инерция — свойство тела сохранять скорость.', ' Она проявляется при торможении.'),
             ('Что такое амортизация', 'Амортизация — постепенный перенос стоимости на расходы.', ' Её считают каждый месяц.'),
             ('Когда платить налог на имущество', 'Налог на имущество платят до первого декабря.', ' Срок один для всех.'),
             ('Что такое выручка', 'Выручка — все деньги от продаж.', ' Расходы в неё не входят.'),
             ('Какая ставка НДС', 'Основная ставка НДС — двадцать процентов.', ' Есть и пониженная ставка.')]


def user_turn(rig, uid, text, wait=0.5):
    """The cloud's user turn: its start, ``wait`` seconds, its final. Returns the clock of the final."""
    rig.w.feed(S.turn_created(uid, 'user', ''))
    rig.pump(wait)
    rig.w.feed(S.turn_done(uid, 'user', text))
    final = rig.w.clock.t
    rig.pump(TICK * 2)
    return final


def test_the_first_portion_comes_within_a_second_in_most_questions_of_a_call(call):
    rig = call(**LIVE_RULES)
    fast = 0
    for n, (question, first, rest) in enumerate(QUESTIONS):
        count = len(rig.cues())
        final = user_turn(rig, f'u{n}', question, wait=0.3)
        rig.job_says(n, first)
        rig.pump(0.2)
        if len(rig.cues()) > count and rig.cues()[count].t - final <= 1.0:
            fast += 1
        rig.job_says(n, first + rest)
        rig.job_ends(n)
        rig.pump(8.0)
    assert fast >= 0.8 * len(QUESTIONS), f'the first portion came within a second in {fast} of {len(QUESTIONS)} questions'


def test_the_full_answer_continues_from_the_same_cursor_and_the_question_is_not_said_again(call):
    rig = call(**LIVE_RULES)
    question, first, rest = QUESTIONS[0]
    final = user_turn(rig, 'u1', question, wait=0.3)
    rig.job_says(0, first)
    rig.pump(0.5)
    assert rig.cues(), 'the first portion was not said'
    first_cue = rig.cues()[-1]
    assert first_cue.t - final <= 1.0, f'the first portion took {first_cue.t - final}s'
    rig.job_says(0, first + rest)
    rig.job_ends(0)
    rig.pump(1.0)
    said = rig.said()
    assert any('торможении' in t for t in said), f'the full answer did not go on from the cursor: {said}'
    assert not any('что такое инерция' in t.lower() for t in said), 'the question was said again'
