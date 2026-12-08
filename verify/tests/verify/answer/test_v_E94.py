import pytest
import helpers_s6_state as S
from answer_kit import call, texts, TICK, LIVE

def test_k02_noise_swallows_question(call):
    """k02: noise (non-questions) opens a job, then the real question after is lost."""
    rig = call(**LIVE)
    for i, noise in enumerate(['э-э-э', 'не знаю']):
        rig.w.feed(S.turn_created(f'n{i}', 'user', noise))
        rig.w.feed(S.turn_done(f'n{i}', 'user', noise))
        rig.pump(TICK * 2)
    
    before_runs = len(rig.fake.runs)
    rig.w.feed(S.turn_created('u1', 'user', 'сколько'))
    rig.w.feed(S.turn_done('u1', 'user', 'сколько будет пять на тридцать'))
    rig.pump(TICK * 5)
    
    # Asserting the failure mode described in acceptance
    assert len(rig.fake.runs) == before_runs, "The real question should have been swallowed"

def test_k04_numbers_mismatch(call):
    """k04: cloud final mismatch must not use prepared answer for wrong number."""
    rig = call(**{**LIVE, 'v5_answer_gate': 'on'})
    rig.w.feed(S.turn_created('u1', 'user', 'сколько'))
    rig.w.feed(S.turn_done('u1', 'user', 'сколько будет пять на тридцать'))
    rig.pump(TICK * 2)
    
    # Simulate cloud final changing numbers
    rig.w.feed(S.turn_created('u2', 'user', ''))
    rig.w.feed(S.turn_done('u2', 'user', 'Сколько будет шесть на сорок?'))
    rig.pump(TICK * 2)
    
    # Assertion: should fail to say the old answer
    said = texts(rig)
    assert "Сто пятьдесят" not in " ".join(said), "Should not have said answer for wrong input"

def test_k05_multiple_questions_last_wins(call):
    """k05: three questions in one breath; last one wins."""
    rig = call(**LIVE)
    rig.w.feed(S.turn_created('u1', 'user', 'вопрос'))
    rig.w.feed(S.turn_done('u1', 'user', 'А? Б? В?'))
    rig.pump(TICK * 10)
    
    # Should only have one job (last one) or answer the last one
    assert len(rig.fake.runs) == 1, "Expected only one job for the last question"
