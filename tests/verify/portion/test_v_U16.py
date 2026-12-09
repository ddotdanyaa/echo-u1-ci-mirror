"""V7 U16 (rewrite): a written range is read as the VALUES of its two ends — in replay the portion advances through the forms, false advancement is 0.
Backlog ROW-U16 acceptance: «реплей: продвижение по формам; ложное продвижение 0».

The range flag is the product's own default (the test never switches it on). Real ControlledMedia, NativeMediaSocket,
ShadowEar and FastText via the kit's rig `call` (`repeat_rule` on); the ear is fed the whole sentence the user would say,
with the range spoken as the values of its two ends — the controller's own matcher decides the repeat.
"""
import pytest
from portion_kit import call, index, moved, rig_of, utter

ROMAN = 'Это было в XIII–XV веках в Европе.'
YEARS = 'Города росли в 1941–1945 годах заметно.'

def _answer_of(rig, text):
    rig.asks('u1', 'Когда это было', 0, text)
    rig.pump(0.5)
    return index(rig)

@pytest.mark.parametrize('text,said', [
    (ROMAN, 'это было в тринадцатом пятнадцатом веках в европе'),                    # «XIII–XV» as the ordinal values of its ends
    (ROMAN, 'это было в тринадцатом по пятнадцатом веках в европе'),                 # the joint «по» the ear may drop
    (YEARS, 'города росли в 1941 1945 годах заметно'),                                # «1941–1945» as the figures of its ends
], ids=['roman_ends', 'roman_joint', 'digit_ends'])
def test_a_range_said_by_its_two_ends_advances_the_portion(call, text, said):
    rig = rig_of(call, repeat_rule='on')
    before = _answer_of(rig, text)
    utter(rig, said, speech=0.6, turn='u2', final=said)
    rig.pump(0.5)
    assert moved(rig, before), f'range ends "{said}" did not advance the portion: {rig.said()}'

def test_unrelated_speech_does_not_advance_the_portion(call):
    rig = rig_of(call, repeat_rule='on')
    before = _answer_of(rig, ROMAN)
    utter(rig, 'погода сегодня хорошая', speech=0.6, turn='u2', final='погода сегодня хорошая')
    rig.pump(0.5)
    assert not moved(rig, before), f'unrelated speech advanced the portion (false advancement): {rig.said()}'
