"""V5 E876: the quiz, the speaker asks about his own option. «Ответ А?» after the question with options: ECHO answers at once «да» or «нет» (at «нет» the right letter), no retelling.

Backlog (E876, open, 06.12; owner 25.11 22:50: «Я могу, типа, спросить, типа, ответ А… и он должен, типа, быстро понять, среагировать и сказать да или нет… То есть без мусора»): «реплика «ответ А?» после вопроса с вариантами
даёт одну порцию да/нет; повтор варианта не новый вопрос».
Real ControlledMedia over the job of the rig ``call``. The product owns: «ответ А» after a quiz is a question to the job (not a remark) that SEES the quiz it is about; the job's «нет, Б» is ONE portion, said at once; the same words
said once more are not a new question. Not run on the laptop.
"""
from scenario_kit import started, LIVE_RULES, QUIZ_HINT, QUIZ_Q, TICK, answered, call, job_input, user_turn      # noqa: F401 - call is the fixture

NO = 'Нет, верный ответ Б.'


def quiz_in_play(rig):
    user_turn(rig, 'u1', QUIZ_Q)
    answered(rig, 0, QUIZ_HINT)
    rig.c.max_auto_repeats = 0
    rig.pump(1.0)


def test_my_option_asked_after_the_quiz_is_a_question_whose_job_sees_the_quiz(call):
    rig = call(**LIVE_RULES)
    quiz_in_play(rig)
    user_turn(rig, 'u2', 'Ответ А?')
    assert started(rig, 1), '«ответ А?» got no job: it was taken for a remark'
    seen = job_input(rig, 1).lower()
    assert 'вариант б двадцать процентов' in seen and 'ставка налога' in seen, f'the job cannot judge the option: it does not see the quiz: {seen!r}'


def test_the_no_is_one_portion_with_the_right_letter_said_at_once(call):
    rig = call(**LIVE_RULES)
    quiz_in_play(rig)
    count = len(rig.said())
    final = user_turn(rig, 'u2', 'Ответ А?')
    assert started(rig, 1), '«ответ А?» got no job: it was taken for a remark'
    answered(rig, 1, NO)
    new = rig.said()[count:]
    assert new == [NO], new
    assert rig.cues()[-1].t - final <= 1.5, f'the answer «нет» came {rig.cues()[-1].t - final:.2f} s after the question'
    assert 'вариант' not in new[0].lower() and 'ставка' not in new[0].lower(), 'the option or the question was told again'


def test_the_same_option_said_again_is_not_a_new_question(call):
    rig = call(**LIVE_RULES)
    quiz_in_play(rig)
    user_turn(rig, 'u2', 'Ответ А?')
    assert started(rig, 1), '«ответ А?» got no job: it was taken for a remark'
    answered(rig, 1, NO)
    count = len(rig.said())
    user_turn(rig, 'u3', 'Ответ А')
    if len(rig.fake.runs) > 2:
        rig.job_says(2, '—')
        rig.job_ends(2)
    rig.pump(2.0)
    assert rig.said()[count:] == [], f'the same option said once more made a new answer: {rig.said()[count:]}'


def test_the_letter_of_another_option_is_asked_the_same_way(call):
    rig = call(**LIVE_RULES)
    quiz_in_play(rig)
    count = len(rig.said())
    user_turn(rig, 'u2', 'Ответ Б?')
    assert started(rig, 1), 'the letter «Б» was not taken for a question as the letter «А» is'
    answered(rig, 1, 'Да.')
    assert rig.said()[count:] == ['Да.']
