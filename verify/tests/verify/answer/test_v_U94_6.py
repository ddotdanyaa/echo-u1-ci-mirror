import helpers_s6_state as S
from answer_kit import TICK, LIVE, call, texts, asked

def test_answer_owner_drops_stale_answer_when_question_is_corrected(call):
    """U94.6: the freshness check lives in the answer owner, not in a separate v5_gate judge.
    When the user corrects the question, the answer prepared for the old question must not reach the ear."""
    rig = call(**LIVE)

    asked(rig, 'сколько будет пять на шесть')
    rig.pump(TICK * 2)

    rig.fake.run(0).say('Тридцать.')
    rig.pump(TICK)

    rig.w.feed(S.turn_created('u2', 'user', 'Нет'))
    rig.w.feed(S.turn_done('u2', 'user', 'Нет, семь на восемь'))
    rig.pump(TICK * 5)

    said = texts(rig)
    assert 'Тридцать' not in ' '.join(said), f"stale answer reached the ear after the question changed: {said}"
