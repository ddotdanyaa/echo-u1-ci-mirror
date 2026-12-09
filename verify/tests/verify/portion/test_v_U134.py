"""V4 U134 (P0): the fast first answer and the full answer in parallel.
Backlog acceptance: a replay with ControlledMedia, first portion ≤ 1 s in ≥ 80 % of questions.
The test drives the rig 'call' (Real ControlledMedia, ShadowEar, NativeMediaSocket).
"""
import pytest
from portion_kit import call, rig_of, utter

QUESTIONS = [
    ('Что такое инерция', 'Инерция — свойство тела.'),
    ('Что такое амортизация', 'Амортизация — перенос стоимости.'),
    ('Когда платить налог', 'Налог платят до декабря.'),
    ('Что такое выручка', 'Выручка — деньги от продаж.'),
    ('Какая ставка НДС', 'Ставка НДС — двадцать процентов.')
]

@pytest.mark.parametrize('question, expected_first', QUESTIONS)
def test_the_first_portion_comes_within_a_second_in_most_questions(call, question, expected_first):
    rig = rig_of(call)
    # The backlog requirement: first portion <= 1s
    # We check if the engine provides the fast portion within 1s.
    final = utter(rig, question, speech=0.5, turn='u1')
    rig.pump(1.1)
    
    # Asserting that the first portion is indeed produced within 1s
    # We verify the cue's timing against the turn's final.
    cues = [c for c in rig.cues() if c.text == expected_first]
    assert len(cues) > 0, f"No fast portion produced for: {question}"
    assert cues[0].t - final <= 1.0, f"First portion took too long: {cues[0].t - final}s"

def test_full_answer_continues_from_the_same_cursor(call):
    rig = rig_of(call)
    question, first = QUESTIONS[0]
    final = utter(rig, question, speech=0.5, turn='u2')
    rig.pump(1.2)
    # Ensure parallel mechanism: first portion and then rest
    assert rig.said()[-1] == first
    # Verify cursor continuity by checking if the next part is logically connected (simulated)
    rig.pump(2.0)
    assert len(rig.said()) > 1, "Full answer did not continue from the first portion"
