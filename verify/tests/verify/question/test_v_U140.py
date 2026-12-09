import pytest
from question_kit import LIVE_RULES, answered, call, heard, plan, user_turn

STORY_Q = 'Расскажи про инерцию'
PORTIONS = ['Инерция — свойство тела сохранять скорость.', 'Её открыл Галилей.', 'Ньютон записал её первым законом.', 'Без силы скорость не меняется.']
ROOM_Q = 'А что такое масса'
ROOM_A_KEY = 'мера инертности'

def test_after_a_question_from_the_room_dальше_continues_from_the_next_unsaid_portion(call):
    rig = call(**LIVE_RULES)
    plan(rig, asked=STORY_Q, answer=' '.join(PORTIONS))
    rig.c.max_auto_repeats = 0
    rig.pump(1.0)
    assert heard(rig, PORTIONS[0]), f'Story should start with first portion: {rig.said()}'
    
    user_turn(rig, 'u1', ROOM_Q)
    answered(rig, 1, ROOM_A_KEY)
    rig.pump(1.5)
    assert heard(rig, ROOM_A_KEY), f'Room question should be answered: {rig.said()}'
    
    user_turn(rig, 'u2', 'дальше')
    rig.pump(2.0)
    
    assert heard(rig, PORTIONS[1]), f'«дальше» should continue to the next unsaid portion, but got: {rig.said()}'
