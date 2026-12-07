"""V4 E17.1 (сокращения как состояние кода): the first mention of a term says the full form WITH its abbreviation («Налоговый кодекс Российской Федерации — это НК РФ»);
from then on the call keeps the pair, and in the ACK matcher the abbreviation and the full form are one word: a cue that says «НК РФ» is accepted when the owner repeats
it with the full form, and the other way round. Another abbreviation is never accepted for the term. Real ControlledMedia as the host builds it (helpers_s6_ack.Dictation); time injected."""
import os
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import pytest                                                            # noqa: E402

import helpers_s6_ack as H                                               # noqa: E402

FULL = 'Налоговый кодекс Российской Федерации'
SHORT = 'НК РФ'
SHORT_SECOND = f'{FULL} — это {SHORT}. {SHORT} делится на две части. Общая часть задаёт основные правила.'
FULL_SECOND = f'{SHORT} — это {FULL}. {FULL} делится на две части. Общая часть задаёт основные правила.'


def _second_portion(tmp_path, answer, name):
    d = H.Dictation(tmp_path / name, answer)
    first = d.current
    out = d.say(first, gap=4.0)
    assert out.after == out.before + 1, f'E17.1 precondition: the first portion {first!r} was not accepted whole: {out.before}->{out.after}'
    return d, d.current


def test_the_short_form_is_cued_and_the_full_form_is_accepted(tmp_path):
    d, portion = _second_portion(tmp_path, SHORT_SECOND, 'e17-1a')
    assert SHORT in portion, f'E17.1 precondition: the second portion does not say the short form: {portion!r}'
    out = d.say(portion.replace(SHORT, FULL), gap=4.0)
    assert out.after == out.before + 1 and out.model_calls == 0, f'E17.1: «{FULL}» for «{SHORT}» was not accepted: {out.before}->{out.after}, jobs {out.model_calls}'


def test_the_full_form_is_cued_and_the_short_form_is_accepted(tmp_path):
    d, portion = _second_portion(tmp_path, FULL_SECOND, 'e17-1b')
    assert FULL in portion, f'E17.1 precondition: the second portion does not say the full form: {portion!r}'
    out = d.say(portion.replace(FULL, SHORT), gap=4.0)
    assert out.after == out.before + 1 and out.model_calls == 0, f'E17.1: «{SHORT}» for «{FULL}» was not accepted: {out.before}->{out.after}, jobs {out.model_calls}'


@pytest.mark.parametrize('wrong', ['НДС', 'ФНС РФ'])
def test_another_abbreviation_is_not_accepted_for_the_term(tmp_path, wrong):
    d, portion = _second_portion(tmp_path, SHORT_SECOND, 'e17-1c')
    out = d.say(portion.replace(SHORT, wrong), gap=4.0)
    assert out.after == out.before, f'E17.1: «{wrong}» was taken for «{SHORT}»: {out.before}->{out.after}'
