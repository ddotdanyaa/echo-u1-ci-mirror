"""V5 E873: a quiz on time with options. The question and the options are said aloud; the hint is ONLY the right option, at once, without a retelling of the question, inside the time of the question.

Backlog (E873, open, 06.12): «реплика «вопрос и четыре варианта» даёт один выбранный вариант первой порцией; следующий вопрос обрывает старую подсказку; повтор вариантов не считается ответом пользователя».
Real ControlledMedia over the job of the rig ``call``; the job's words are scripted. What the product owns and the test pins: the whole turn is ONE question for ONE job that sees all the options; the model is told
what to do with options (its instruction); the next question cuts the old hint, whatever the old job still says; the options read again are not an answer and not a question. Not run on the laptop.
"""
from scenario_kit import (FT, started, LIVE_RULES, QUIZ_2, QUIZ_2_HINT, QUIZ_HINT, QUIZ_OPTIONS_AGAIN, QUIZ_Q, TICK, answered, call, job_input, user_turn)      # noqa: F401 - call is the fixture


def test_a_question_with_four_options_is_one_question_for_one_job_that_sees_every_option(call):
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    assert len(rig.fake.runs) == 1, f'{len(rig.fake.runs)} jobs for one quiz question'
    text = job_input(rig, 0).lower()
    assert all(f'вариант {letter}' in text for letter in 'абвг'), f'an option never reached the job: {text!r}'


def test_the_first_portion_is_the_one_right_option_and_not_a_word_of_the_question(call):
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    answered(rig, 0, QUIZ_HINT)
    assert rig.said() == [QUIZ_HINT], rig.said()
    assert 'ставка' not in rig.said()[0].lower() and 'вариант' not in rig.said()[0].lower(), 'the question was told again'


def test_the_instruction_of_the_model_says_what_to_do_with_options():
    """Without it the model retells the question and reads the options out (the case of the owner, 25.11): the answer is the right option alone. Checked on the instruction the host really gives the job (BRAIN_POLICY)."""
    text = FT.BRAIN_POLICY.lower()
    assert 'вариант' in text, 'the job is never told that a question may come with options and the answer is the right option alone'


def test_the_next_question_cuts_the_old_hint_whatever_the_old_job_still_says(call):
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    rig.job_says(0, QUIZ_HINT)
    rig.pump(0.3)
    user_turn(rig, 'u2', QUIZ_2)
    assert started(rig, 1), 'the next question got no job of its own'
    assert rig.fake.run(0).cancelled.is_set(), 'the job of the old question goes on after the next question'
    rig.fake.run(0).script.put(('delta', ' Это налог, который платят с прибыли.'))
    rig.pump(0.5)
    answered(rig, 1, QUIZ_2_HINT)
    said = rig.said()
    assert said[-1] == QUIZ_2_HINT and not any('платят с прибыли' in t for t in said), said


def history_questions(rig):
    return [str(e.get('question', '')) for e in (rig.c.state() or {}).get('history', []) if isinstance(e, dict)]


def test_the_history_keeps_the_whole_quiz_question_with_its_options_not_its_last_sentence(call):
    """Else the next question («ответ А?») is judged against «Вариант Г пятнадцать процентов» alone, and the job cannot say which option is right."""
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    answered(rig, 0, QUIZ_HINT)
    asked = history_questions(rig)
    assert any('ставка' in q.lower() and 'вариант а' in q.lower() and 'вариант г' in q.lower() for q in asked), f'the quiz question is not kept whole: {asked}'


def test_a_plain_next_question_while_the_old_hint_streams_cuts_it_too(call):
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    rig.job_says(0, QUIZ_HINT)
    rig.pump(0.3)
    user_turn(rig, 'u2', 'Что такое амортизация')
    assert started(rig, 1), 'a plain next question got no job while the old hint streams'
    assert rig.fake.run(0).cancelled.is_set(), 'the old job goes on after the next question'


def test_the_options_said_again_are_neither_an_answer_nor_a_new_question(call):
    rig = call(**LIVE_RULES)
    rig.c.max_auto_repeats = 0
    user_turn(rig, 'u1', QUIZ_Q)
    answered(rig, 0, QUIZ_HINT)
    before, asked_before = list(rig.said()), history_questions(rig)
    user_turn(rig, 'u2', QUIZ_OPTIONS_AGAIN)
    if len(rig.fake.runs) > 1:
        rig.job_says(1, '—')
        rig.job_ends(1)
    rig.pump(2.0)
    assert rig.said() == before, f'the options read again made ECHO speak: {rig.said()[len(before):]}'
    assert history_questions(rig) == asked_before, f'the options read again changed the history: {history_questions(rig)} instead of {asked_before}'
