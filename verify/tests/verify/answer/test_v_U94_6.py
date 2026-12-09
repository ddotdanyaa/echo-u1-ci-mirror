import helpers_s6_state as S
from answer_kit import TICK, LIVE, call, texts, asked

def test_controller_filters_stale_answer_on_question_change(call):
    """
    Ensure the controller filters out stale answers when the user corrects the question.
    This test must FAIL on current code (stale answer should be audible).
    """
    rig = call(**{**LIVE, 'v5_answer_gate': 'on'})
    
    # 1. Ask initial question
    asked(rig, 'сколько будет пять на шесть')
    rig.pump(TICK * 2)
    
    # 2. Force the controller to prepare a 'stale' answer for the first question
    # Using rig.fake.run(0) ensures the answer is generated for the first job
    rig.fake.run(0).say('Тридцать.')
    rig.pump(TICK)
    
    # 3. User corrects the question
    rig.w.feed(S.turn_created('u2', 'user', 'Нет, семь на восемь'))
    rig.w.feed(S.turn_done('u2', 'user', 'Нет, семь на восемь'))
    rig.pump(TICK * 5)
    
    # 4. Assert behavior: The answer 'Тридцать' (stale) must not be in the spoken text
    said = texts(rig)
    assert 'Тридцать' not in ' '.join(said), f"FAILED: Stale answer 'Тридцать' was heard despite question change: {said}"
