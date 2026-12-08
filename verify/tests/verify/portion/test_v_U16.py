"""V6 U16: a written range («XIII–XV веках», «1941–1945») is matched by the VALUES of its two ends and read as two ends.
Backlog: replay: advancement through forms; false advancement 0.

Real ControlledMedia, NativeMediaSocket, ShadowEar and FastText (rig `call` with `repeat_rule` on).
"""
import pytest
from portion_kit import call, index, moved, rig_of, state, utter

def answer_of(rig, text):
    # Setup the answer in the system
    rig.asks('u1', 'Когда это было', 0, text)
    rig.pump(0.5)
    return index(rig)

def test_roman_range_ends_move_portion(call):
    rig = rig_of(call, repeat_rule='on')
    text = 'Это было в XIII–XV веках в Европе.'
    before = answer_of(rig, text)
    # Saying "тринадцатом пятнадцатом" should match "XIII–XV"
    utter(rig, 'тринадцатом пятнадцатом', speech=0.6, turn='u2', final='тринадцатом пятнадцатом')
    rig.pump(0.5)
    assert moved(rig, before), f'Roman range ends "тринадцатом пятнадцатом" did not move: {rig.said()}'

def test_digit_range_ends_move_portion(call):
    rig = rig_of(call, repeat_rule='on')
    text = 'Города росли в 1941–1945 годах заметно.'
    before = answer_of(rig, text)
    # Saying "тысяча девятьсот сорок один тысяча девятьсот сорок пять" should match "1941–1945"
    utter(rig, 'тысяча девятьсот сорок один тысяча девятьсот сорок пять', speech=0.6, turn='u2', final='тысяча девятьсот сорок один тысяча девятьсот сорок пять')
    rig.pump(0.5)
    assert moved(rig, before), f'Digit range ends did not move: {rig.said()}'

def test_unrelated_speech_does_not_move_portion(call):
    rig = rig_of(call, repeat_rule='on')
    text = 'Это было в XIII–XV веках в Европе.'
    before = answer_of(rig, text)
    utter(rig, 'погода сегодня хорошая', speech=0.6, turn='u2', final='погода сегодня хорошая')
    rig.pump(0.5)
    assert not moved(rig, before), 'unrelated speech caused a false move'
