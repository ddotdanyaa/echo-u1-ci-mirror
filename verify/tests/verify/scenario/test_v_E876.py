"""V5 E876: quiz check, asking about one of the options. «Ответ А?» after the question with options: ECHO answers «да» or «нет» at once, without retelling the question.

Acceptance: «реплика «ответ А?» после вопроса с вариантами даёт одну порцию да/нет; повтор варианта не новый вопрос».
"""
from scenario_kit import (LIVE_RULES, QUIZ_Q, QUIZ_HINT, answered, call, started, user_turn)

def test_answer_a_is_a_direct_yes_or_no(call):
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    answered(rig, 0, QUIZ_HINT)
    
    # User asks for option A
    user_turn(rig, 'u2', 'Ответ А?')
    
    # Verify a new job was started (the question about the option)
    assert started(rig, 1), '«Ответ А?» was not processed as a question'
    
    # We expect a short yes/no answer
    answered(rig, 1, 'Нет, верный ответ Б.')
    
    said = rig.said()
    # The last answer should be the 'No' response
    assert said[-1] == 'Нет, верный ответ Б.', f'Unexpected answer: {said[-1]}'
    
    # Verify no retelling of the question
    for s in said:
        assert 'ставка налога' not in s.lower(), f'Question was retold: {s}'
        assert 'вариант а' not in s.lower(), f'Option was retold: {s}'

def test_repeated_option_is_not_a_new_question(call):
    rig = call(**LIVE_RULES)
    user_turn(rig, 'u1', QUIZ_Q)
    answered(rig, 0, QUIZ_HINT)
    
    # Repeat the options
    start_count = len(rig.said())
    user_turn(rig, 'u2', 'Вариант А десять процентов')
    
    # Should not trigger a new job/answer
    assert not started(rig, 1), 'Repeating an option triggered a new question/answer'
