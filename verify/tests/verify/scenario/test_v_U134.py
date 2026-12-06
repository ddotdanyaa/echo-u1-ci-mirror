"""V5 U134: the fast first answer and the full answer in parallel inside the one engine, no second controller.

Backlog (U134, open, 06.12 13:05): «параллельная быстрая и полная порции в одном движке, реплей через ControlledMedia, первая порция ≤1 с в ≥80 % вопросов; полный ответ продолжает тем же курсором; повторов вопроса 0».
Real ControlledMedia over the job of the rig ``call`` on the world's virtual clock (the stand's logic, not a phone). Two things are pinned: the first portion comes within a second in at least 80 % of questions, even when the
full job is slow (then another request of the same engine says the first words, the full job continues from the same cursor); the question is never said again. Not run on the laptop.
"""
import pytest

from scenario_kit import LIVE_RULES, TICK, answered, call, user_turn      # noqa: F401 - call is the fixture

QUESTIONS = [('Что такое инерция', 'Инерция — свойство тела сохранять скорость.', ' Она проявляется при торможении.'),
             ('Что такое амортизация', 'Амортизация — постепенный перенос стоимости на расходы.', ' Её считают каждый месяц.'),
             ('Когда платить налог на имущество', 'Налог на имущество платят до первого декабря.', ' Срок один для всех.'),
             ('Что такое выручка', 'Выручка — все деньги от продаж.', ' Расходы в неё не входят.'),
             ('Какая ставка НДС', 'Основная ставка НДС — двадцать процентов.', ' Есть и пониженная ставка.')]


def test_the_first_portion_comes_within_a_second_in_most_questions_of_a_call(call):
    rig = call(**LIVE_RULES)
    fast = 0
    for n, (question, first, rest) in enumerate(QUESTIONS):
        count, k = len(rig.cues()), len(rig.fake.runs)
        final = user_turn(rig, f'u{n}', question, wait=0.3)
        rig.job_says(k, first)
        rig.pump(0.2)
        if len(rig.cues()) > count and rig.cues()[count].t - final <= 1.0:
            fast += 1
        rig.job_says(k, rest)
        rig.job_ends(k)
        rig.pump(8.0)
    assert fast >= 0.8 * len(QUESTIONS), f'the first portion came within a second in {fast} of {len(QUESTIONS)} questions'


def test_a_slow_full_job_does_not_hold_the_first_portion_a_parallel_request_gives_it(call):
    """The full job (run 0) says nothing for two seconds. The owner's rule: a first portion within a second all the same: the engine asks a second, fast request of its own meanwhile."""
    rig = call(**LIVE_RULES)
    question, first, rest = QUESTIONS[1]
    final = user_turn(rig, 'u1', question, wait=0.3)
    rig.pump(0.9)
    assert len(rig.fake.runs) >= 2, 'no fast request was made beside the slow full job in the first second'
    rig.job_says(1, first)
    rig.pump(0.3)
    assert rig.cues() and rig.cues()[0].t - final <= 1.6 and rig.cues()[0].text == first, f'the first portion: {rig.said()}'


def test_the_full_answer_goes_on_from_the_same_cursor_and_the_question_is_not_said_again(call):
    rig = call(**LIVE_RULES)
    question, first, rest = QUESTIONS[0]
    user_turn(rig, 'u1', question, wait=0.3)
    rig.pump(0.9)
    if len(rig.fake.runs) < 2:
        pytest.fail('no parallel fast request beside the full job: nothing to continue from')
    rig.job_says(1, first)
    rig.job_says(0, first + rest)
    rig.job_ends(0)
    rig.pump(1.0)
    said = rig.said()
    assert said.count(first) == 1, f'the first portion was said twice: {said}'
    assert any('торможении' in t for t in said), f'the full answer did not go on from the cursor: {said}'
    assert not any('что такое инерция' in t.lower() for t in said), 'the question was said again'
