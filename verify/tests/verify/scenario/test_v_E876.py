"""V5 E876: quiz check, asking about one of the options. «Ответ А?» after the question with options: ECHO answers «да» or «нет» at once, without retelling the question.

Acceptance: «реплика «ответ А?» после вопроса с вариантами даёт одну порцию да/нет; повтор варианта не новый вопрос».
"""
from scenario_kit import (LIVE_RULES, QUIZ_Q, QUIZ_HINT, answered, call, user_turn)


def test_answer_a_is_a_direct_yes_or_no(call):
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    answered(rig, 0, QUIZ_HINT)

    before = len(rig.said())
    user_turn(rig, 'u2', 'Ответ А?')

    # Acceptance: «ответ А?» gives one portion of yes/no — a new cue must appear
    said_after = rig.said()
    assert len(said_after) > before, f'«Ответ А?» produced no answer at all: {said_after}'

    new_cue = said_after[-1]
    # The answer must be a yes/no, not a retelling of the question
    low = new_cue.lower()
    assert 'да' in low or 'нет' in low, f'«Ответ А?» answer is not a yes/no: {new_cue!r}'
    assert 'ставка налога' not in low, f'Question was retold in the answer: {new_cue!r}'
    assert 'вариант а' not in low and 'вариант б' not in low, f'Options were retold in the answer: {new_cue!r}'


def test_repeated_option_is_not_a_new_question(call):
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    answered(rig, 0, QUIZ_HINT)

    before = len(rig.said())
    user_turn(rig, 'u2', 'Вариант А десять процентов')

    # Acceptance: repeating an option is not a new question — no new cue
    assert len(rig.said()) == before, f'Repeating an option produced a new answer: {rig.said()[before:]}'
