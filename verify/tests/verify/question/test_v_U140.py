"""V5 U140 (U-new-10, P0): the return to the place of a story after a question from the room. Backlog acceptance: a replay — a story, a question, the answer, «дальше» goes on from the next unsaid portion, 10 of 10.

Real ControlledMedia, ShadowEar, NativeMediaSocket (rig ``call``): the story is the answer of the job (four portions, the first said), the question from the room is a second job and its answer, then the owner says «дальше».
Silent repeats are off (``max_auto_repeats`` 0), so only what the owner asked comes. One scene is enough to pin the behaviour; the backlog's ten forms reduce to the same one. Not run on the laptop. A red test is a defect card for the family K (the judge).
"""
import pytest

from question_kit import LIVE_RULES, answered, call, heard, plan, user_turn      # noqa: F401 - call is the fixture

STORY_Q = 'Расскажи про инерцию'
PORTIONS = ['Инерция — свойство тела сохранять скорость.', 'Её открыл Галилей.', 'Ньютон записал её первым законом.', 'Без силы скорость не меняется.']
ROOM_Q = 'А что такое масса'
ROOM_A = 'Масса — мера инертности тела.'


def test_after_a_question_from_the_room_dальше_continues_from_the_next_unsaid_portion(call):
    rig = call(**LIVE_RULES)
    plan(rig, asked=STORY_Q, answer=' '.join(PORTIONS))
    rig.c.max_auto_repeats = 0
    assert rig.said() == [PORTIONS[0]], f'precondition: the story began with its first portion: {rig.said()}'
    rig.pump(1.0)
    user_turn(rig, 'u1', ROOM_Q)
    answered(rig, 1, ROOM_A)
    rig.pump(1.5)
    assert heard(rig, 'мера инертности'), f'precondition: the room question was answered: {rig.said()}'
    before = len(rig.said())
    user_turn(rig, 'u2', 'дальше')
    rig.pump(2.0)
    after = rig.said()[before:]
    assert heard(rig, 'открыл Галилей'), f'«дальше» must continue with the next unsaid portion of the story: {rig.said()}'
    assert not any(PORTIONS[0] in s for s in after), f'«дальше» must not restart the story from its first portion: {after}'
