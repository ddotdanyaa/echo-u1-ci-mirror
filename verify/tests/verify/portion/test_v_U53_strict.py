"""V4 U53, the strict half: the last word of a repeat may be cut or heard in another form (``test_v_U53``), but a NUMBER and the word «не» stay strict. The last word of a portion that is a number
heard as another number, or «не» heard as «на» or «ни», is no confirmation of the portion; the same number and the same «не» confirm it (controls).

Real ControlledMedia, ShadowEar, NativeMediaSocket (rig ``call``) as ``test_v_U53``: the answer of the job is one portion, the repeat is the ear's text and the cloud's final of it. Not run on the laptop.
A red test is a defect card for the family K (the judge) or P.
"""
import pytest

import helpers_s6_state as S
from portion_kit import call, rig_of, state, utter      # noqa: F401 - call is the fixture

ASKED = 'Какой срок платежа?'
NUMBER_PORTION = 'Платёж вносится до 25.'
NOT_PORTION = 'Платить можно или не.'


def portion_said_and_waiting(rig, answer):
    rig.asks('u1', ASKED, 0, answer)
    assert rig.said() == [answer], f'precondition: the portion was said once: {rig.said()}'
    assert not state(rig).get('completed'), 'precondition: nobody has repeated the portion yet'
    rig.pump(0.5)


def repeat(rig, heard):
    utter(rig, heard, speech=2.0, turn='u3', final=heard)
    rig.pump(0.5)


def test_a_number_heard_as_another_number_at_the_end_confirms_nothing(call):
    rig = rig_of(call, max_auto_repeats=3)
    portion_said_and_waiting(rig, NUMBER_PORTION)
    repeat(rig, 'платёж вносится до двадцать шесть')
    assert not state(rig).get('completed'), f'the last word is another number (26 for 25), the portion must not be counted: {rig.said()}'


def test_the_same_number_at_the_end_confirms_the_portion(call):
    rig = rig_of(call, max_auto_repeats=3)
    portion_said_and_waiting(rig, NUMBER_PORTION)
    repeat(rig, 'платёж вносится до двадцать пять')
    assert state(rig).get('completed'), f'the same number at the end must count the portion: {rig.said()}'


@pytest.mark.parametrize('heard', ['платить можно или на', 'платить можно или ни'], ids=['na', 'ni'])
def test_not_heard_as_another_word_at_the_end_confirms_nothing(call, heard):
    rig = rig_of(call, max_auto_repeats=3)
    portion_said_and_waiting(rig, NOT_PORTION)
    repeat(rig, heard)
    assert not state(rig).get('completed'), f'the last word «не» was heard as another word, the portion must not be counted: {rig.said()}'


def test_the_same_not_at_the_end_confirms_the_portion(call):
    rig = rig_of(call, max_auto_repeats=3)
    portion_said_and_waiting(rig, NOT_PORTION)
    repeat(rig, 'платить можно или не')
    assert state(rig).get('completed'), f'the same «не» at the end must count the portion: {rig.said()}'
