"""V4 E17.1 (сокращения): in the ACK matcher an abbreviation and its full form are the same word. The cue says «Налоговый кодекс Российской Федерации», the owner
repeats «НК РФ» (and the other way round): the repeat is accepted on both forms. Real ControlledMedia as the host builds it (helpers_s6_ack.Dictation); time injected."""
import os
import sys

_TESTS = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _TESTS not in sys.path:
    sys.path.insert(0, _TESTS)

import pytest                                                            # noqa: E402

import helpers_s6_ack as H                                               # noqa: E402

FULL = 'Налоговый кодекс Российской Федерации'
SHORT = 'НК РФ'
FULL_ANSWER = f'{FULL} — главный закон о налогах страны. Он делится на две части. Общая часть задаёт основные правила.'
SHORT_ANSWER = f'{SHORT} — главный закон о налогах страны. Он делится на две части. Общая часть задаёт основные правила.'


def _first(tmp_path, answer):
    d = H.Dictation(tmp_path / 'e17-1', answer)
    return d, d.current


def test_the_full_form_is_cued_and_the_short_form_is_accepted(tmp_path):
    d, portion = _first(tmp_path, FULL_ANSWER)
    assert FULL.casefold() in portion.casefold(), f'E17.1 precondition: the first portion does not hold the full form: {portion!r}'
    out = d.say(portion.replace(FULL, SHORT), gap=4.0)
    assert out.after == out.before + 1 and out.model_calls == 0, f'E17.1: «{SHORT}» for «{FULL}» was not accepted: {out.before}->{out.after}, jobs {out.model_calls}'


def test_the_short_form_is_cued_and_the_full_form_is_accepted(tmp_path):
    d, portion = _first(tmp_path, SHORT_ANSWER)
    assert SHORT.casefold() in portion.casefold(), f'E17.1 precondition: the first portion does not hold the short form: {portion!r}'
    out = d.say(portion.replace(SHORT, FULL), gap=4.0)
    assert out.after == out.before + 1 and out.model_calls == 0, f'E17.1: «{FULL}» for «{SHORT}» was not accepted: {out.before}->{out.after}, jobs {out.model_calls}'


@pytest.mark.parametrize('wrong', ['НДС', 'ФНС РФ'])
def test_another_abbreviation_is_not_accepted_for_the_term(tmp_path, wrong):
    d, portion = _first(tmp_path, FULL_ANSWER)
    out = d.say(portion.replace(FULL, wrong), gap=4.0)
    assert out.after == out.before, f'E17.1: «{wrong}» was taken for «{FULL}»: {out.before}->{out.after}'
