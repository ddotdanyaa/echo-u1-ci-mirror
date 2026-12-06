"""V E19: STOP survives a reconnect and a reconnect never moves the cursor twice (MST T03/T04).

Real ControlledMedia + NativeMediaSocket through ``helpers_s6_state.World`` (the phone, the cloud and the synthesis are fakes; the clock is fake).
Backlog acceptance of E19: «STOP сохраняется; reconnect не двигает дважды». Scene: a long answer is spoken in portions, the owner says «стоп» (the portion is paused,
the plan kept), the line drops and the phone dials again (twice), then «продолжай»: the paused portion is said again - not the next one, not nothing.
Not run on the laptop. A red test is a defect card for the reconnect path (``_begin_call``).
"""
import logging
import os
import sys

import pytest

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import helpers_s6_state as S                                              # noqa: E402

TOPIC = S.TOPICS[0]


@pytest.fixture(autouse=True)
def quiet():
    logging.disable(logging.CRITICAL)
    yield
    logging.disable(logging.NOTSET)


def spoken(world):
    return [cue.text for cue in world.cues if not cue.diagnostic]


def owner_says(world, uid, text):
    world.feed(S.turn_created(uid, 'user', text.split()[0]))
    world.feed(S.turn_done(uid, 'user', text))


def open_answer_then_stop(world):
    owner_says(world, 'u1', TOPIC.question)
    world.feed(S.turn_done('a1', 'assistant', TOPIC.answer))
    world.advance(5.0)
    heard = spoken(world)
    assert heard, 'precondition: the first portion of the answer was said'
    owner_says(world, 'u2', 'стоп')
    world.advance(3.0)
    return heard


def test_stop_survives_two_reconnects_and_the_cursor_is_not_moved():
    world = S.World()
    try:
        heard = open_answer_then_stop(world)
        before = world.state()
        assert before.get('paused'), 'precondition: «стоп» paused the answer'
        world.reconnect()
        world.reconnect()
        after = world.state()
        assert after.get('paused'), 'the pause was lost by the reconnect: the answer would go on by itself'
        assert (after['revision'], after['chunk_index']) == (before['revision'], before['chunk_index']), 'a reconnect moved the cursor'
        assert spoken(world) == heard, 'a reconnect said something by itself while the answer was paused'
    finally:
        world.close()


def test_resume_after_stop_and_reconnect_says_the_paused_portion_again():
    world = S.World()
    try:
        heard = open_answer_then_stop(world)
        index = world.state()['chunk_index']
        world.reconnect()
        owner_says(world, 'u3', 'продолжай')
        world.advance(5.0)
        said = spoken(world)[len(heard):]
        assert said, 'after «стоп», a reconnect and «продолжай» nothing was said'
        assert said[0] == heard[-1], 'the paused portion has to come again, not another one: %r' % (said,)
        assert world.state()['chunk_index'] in (index, index + 1), 'the cursor moved by more than the one portion that was said again'
    finally:
        world.close()
