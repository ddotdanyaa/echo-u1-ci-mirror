"""V4 U43 (P1, remainder of U36 and D5): numbers. (a) a calculation at the witnesses' disagreement is said WITHOUT its condition («Сто пятьдесят» instead of «пять на тридцать — сто пятьдесят»): an error of the number cannot be caught by ear; (b) a number said by digits («четыре два два») is not one number; (c) the English numerals by words (``two hundred``) give none.

Backlog acceptance: (а) the answer of a calculation names the operands when the ear and the cloud differ; (б, в) the protected atoms of ControlledMedia give ONE number for «четыре два два», «four two two», «two hundred twenty two» (and «422»), and another for another number.
(b, c): the product's own ``ControlledMedia._protected_atoms``, whole families of spellings, with the neighbours that must stay apart. (a): the real controller on the rig ``call`` with ``quick_math``. (г) is a measurement after the ear's dictionary: not here. Not run on the laptop.
"""
import pytest

from answer_kit import call      # noqa: F401 - call is the fixture
from echo_sync.controlled_media import ControlledMedia
from test_h4_ear_first import final, speaks

FOUR_TWO_TWO = ['четыре два два', 'four two two', '422', 'четыреста двадцать два', 'four hundred twenty two']
OTHER = ['четыре два три', 'four two three', '423', 'четыреста двадцать три', 'four hundred twenty three']


def number(text):
    return frozenset(atom for atom in ControlledMedia._protected_atoms(text)[0] if atom.startswith('#'))


@pytest.mark.parametrize('text', FOUR_TWO_TWO)
def test_every_spelling_of_the_same_number_is_one_number(text):
    got = number(text)
    assert len(got) == 1, f'U43: {text!r} gives {sorted(got)}: one number is expected'
    assert got == number('422'), f'U43: {text!r} is not the number of «422»: {sorted(got)} / {sorted(number("422"))}'


@pytest.mark.parametrize('text', OTHER)
def test_the_neighbour_number_stays_another_number(text):
    got = number(text)
    assert len(got) == 1 and got == number('423') and got != number('422'), (text, sorted(got))


@pytest.mark.parametrize('text', ['two hundred twenty two', 'two hundred', 'two two two'])
def test_english_numerals_by_words_give_one_number(text):
    got = number(text)
    assert len(got) == 1, f'U43 (c): {text!r} gives {sorted(got)}: one number is expected'


def test_two_hundred_twenty_two_is_222_and_not_the_number_of_its_neighbour():
    assert number('two hundred twenty two') == number('222') == number('two two two') != number('two hundred twenty three')


def test_a_number_by_digits_in_a_sentence_is_the_number_of_the_digits():
    assert number('в статье четыре два два') == number('в статье 422') and len(number('в статье 422')) == 1


@pytest.mark.parametrize('ear_text, cloud_text', [
    ('сколько будет пять умножить на тридцать', 'Сколько будет шесть умножить на тридцать'),
    ('сколько будет сорок разделить на пять', 'Сколько будет сорок разделить на восемь'),
])
def test_a_calculation_at_the_disagreement_of_the_witnesses_names_its_operands(call, ear_text, cloud_text):
    rig = call(fast_text='on', ear_release='on', quick_math='on')
    rig.c.quick_math = rig.c.two_witnesses = True      # as the host sets them from the profile (the rig does it only for a live profile file)
    speaks(rig, ear_text, turn='u1', announced=0.5, speech=1.0)
    final(rig, 'u1', cloud_text)
    rig.pump(5.0)
    for n, run in enumerate(rig.fake.runs):
        if run.acked.is_set() and not run.ended.is_set():
            rig.job_says(n, 'Сто восемьдесят.')
            rig.job_ends(n)
    rig.pump(2.0)
    said = rig.said()
    assert said, 'U43: a calculation was not answered at all'
    bare = [text for text in said if len(number(text)) < 3]
    assert not bare, f'U43: the answer of the calculation does not name its operands (operands and result are three numbers): {bare}'
