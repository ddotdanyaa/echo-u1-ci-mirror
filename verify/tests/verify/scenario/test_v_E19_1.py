"""V E19.1: a reconnect in the middle of a plan (the controller is built again over the same file; ``ear_unasked``, ``call_began``, the plan live in the process).

Real ControlledMedia + NativeMediaSocket through ``helpers_s6_state.World`` (fake phone, cloud, synthesis and clock). Backlog acceptance of E19.1: «без двойного NEXT, старый план не оживает,
стоп не теряется, настройки те же, часы вопроса не обнуляются» (the line drops in the middle of the plan, within RECONNECT_WINDOW_S).
Not run on the laptop. A red test is a defect card for the reconnect path of ``controlled_media.py`` (``_begin_call``).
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


def answer_in_the_middle(world):
    owner_says(world, 'u1', TOPIC.question)
    world.feed(S.turn_done('a1', 'assistant', TOPIC.answer))
    world.advance(5.0)
    heard = spoken(world)
    assert heard, 'precondition: the first portion of the plan was said'
    return heard


def test_one_next_after_a_reconnect_in_the_middle_of_the_plan_moves_it_by_one_portion():
    world = S.World()
    try:
        heard = answer_in_the_middle(world)
        world.advance(10.0)
        heard = spoken(world)
        index = world.state()['chunk_index']
        world.reconnect()
        assert spoken(world) == heard, 'the reconnect itself said something (a second NEXT of the plan)'
        owner_says(world, 'u2', 'дальше')
        world.advance(5.0)
        said = spoken(world)[len(heard):]
        assert len(said) == 1, 'one «дальше» must give exactly one portion, got %r' % (said,)
        assert world.state()['chunk_index'] <= index + 2, 'the cursor jumped over more than one portion'
    finally:
        world.close()


def test_the_clock_of_the_question_is_not_zeroed_by_a_reconnect_inside_the_window():
    world = S.World()
    try:
        answer_in_the_middle(world)
        began = world.controller.call_began
        world.advance(30.0)
        world.reconnect()
        assert world.controller.call_began == began, 'the call clock was zeroed: the question looks new after the line came back'
    finally:
        world.close()


def test_a_stop_given_before_the_break_is_not_lost_and_the_old_plan_does_not_wake_up():
    world = S.World()
    try:
        heard = answer_in_the_middle(world)
        owner_says(world, 'u2', 'стоп')
        world.advance(3.0)
        world.reconnect()
        world.advance(30.0)
        assert world.state().get('paused'), 'the stop was lost by the reconnect'
        assert spoken(world) == heard, 'the old plan woke up after the reconnect and spoke by itself'
    finally:
        world.close()
