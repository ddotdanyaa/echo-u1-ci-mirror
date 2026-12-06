"""V6 U16: «a written range («XIII–XV веках», «1941–1945») is matched by the VALUES of its two ends and read as two ends; the number of the range is the owner's rule, not a switch». Decision of the coordinator
(06 Dec, P2): the code of the ranges is on in every call (the neighbour mechanics: the numbers of ``ru_numbers`` are read the same way always); the key ``number_ranges`` leaves ``settings.DEFAULTS`` and the host.
The replay of the call 20261106-111421 (stuck 3→5) needs the recorded audio and stays with the cloud replay; here: the key is gone, the ranges are on of themselves, the forms of the two ends and the century paradigm hold with no call to ``set_ranges``."""
import inspect

import pytest
from echo_sync import controlled_host, ru_alignment as ra, settings, speech_text

ROMAN, YEARS = 'Это было в XIII–XV веках в Европе.', 'Города росли в 1941–1945 годах заметно.'


def test_the_key_is_gone_and_the_host_does_not_switch_the_ranges():
    assert 'number_ranges' not in settings.DEFAULTS
    assert 'number_ranges' not in settings.resolve({})
    host = inspect.getsource(controlled_host)
    assert 'number_ranges' not in host and 'set_ranges(' not in host


def test_the_ranges_are_on_of_themselves():
    assert ra.RANGES is True and speech_text.RANGES is True


@pytest.mark.parametrize('portion,heard', [
    (ROMAN, 'это было в тринадцатом пятнадцатом веках в европе'),
    (ROMAN, 'это было в XIII по XV веках в европе'),
    (YEARS, 'города росли в 1941 1945 годах заметно'),
])
def test_a_range_said_by_its_two_ends_counts_with_no_setting(portion, heard):
    assert ra.match_current(heard, portion) == 'ack'


def test_another_pair_of_ends_is_no_range_said():
    assert ra.match_current('это было в тринадцатом шестнадцатом веках в европе', ROMAN) != 'ack'
    assert ra.match_current('города росли в 1941 1946 годах заметно', YEARS) != 'ack'
