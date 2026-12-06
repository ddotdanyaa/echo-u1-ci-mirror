"""V U39 (the visible half of the question slot): a NEW question takes away the sound of the old one that is already queued.

Real ControlledMedia + NativeMediaSocket through ``helpers_s6_state.World`` (fake phone, cloud, synthesis and clock). Backlog acceptance of U39: «тест "новый вопрос снимает уже поставленный в очередь звук старого"».
Scene: the synthesis of the first portion of answer A is still running (held) when the owner asks question B; the synthesis is released: nothing of A is played over or after B.
The structural half of the row (one object for the fields of a question, ``scripts/state_owners.py``) is the epic U94 and is not tested here. Not run on the laptop.
"""
import logging
import os
import sys

import pytest

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import helpers_s6_state as S                                              # noqa: E402

A, B = S.TOPICS[0], S.TOPICS[1]


@pytest.fixture(autouse=True)
def quiet():
    logging.disable(logging.CRITICAL)
    yield
    logging.disable(logging.NOTSET)


def owner_says(world, uid, text):
    world.feed(S.turn_created(uid, 'user', text.split()[0]))
    world.feed(S.turn_done(uid, 'user', text))


def test_the_sound_of_an_old_answer_in_the_queue_is_taken_away_by_a_new_question():
    world = S.World()
    try:
        world.hold_synthesis()
        owner_says(world, 'u1', A.question)
        world.feed(S.turn_done('a1', 'assistant', A.answer))
        world.advance(1.0)
        owner_says(world, 'u2', B.question)
        world.feed(S.turn_done('a2', 'assistant', B.answer))
        world.release_synthesis()
        world.advance(8.0)
        texts = [cue.text for cue in world.cues if not cue.diagnostic]
        old = [t for t in texts if S.normalize(t) and S.normalize(t) in S.normalize(A.answer) and S.normalize(t) not in S.normalize(B.answer)]
        assert texts, 'precondition: something was said'
        assert not old, 'the sound of the answer to the OLD question was played after the new question: %r' % (old,)
        assert any(S.normalize(t) in S.normalize(B.answer) for t in texts), 'the answer to the new question was not said: %r' % (texts,)
    finally:
        world.close()
