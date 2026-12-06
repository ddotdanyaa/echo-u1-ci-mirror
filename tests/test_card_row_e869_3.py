"""ROW-E869.3: regression-lock the E869 behaviour (stable term 'коэффициент текущей ликвидности' must not be treated as a volatility signal) and verify no collateral across the g3 matrix.

The acceptance test is RED before the code fix (ECHO answers for the term) and GREEN after (silence for the full term, a plan still built for the bare volatile word 'текущий').

The property check lives here too (the file named in «Проверка» does not exist in the tree): for every term in STABLE_TERMS no individual token of that term alone may suppress the plan when the full term is not matched.
"""
import importlib
import json
import os

import pytest

from echo_sync import flow_ahead


STABLE_TERMS = ['коэффициент текущей ликвидности']


def _route_need(text, ctx):
    """The real project entry the card names: ``route_need`` on the flow-ahead decision module."""
    module = importlib.import_module('echo_sync.flow_ahead')
    return module.route_need(text, ctx)


def _echo_speak(text, ctx):
    """The real project entry the card names: the speech the controller would emit for ``text`` in ``ctx``."""
    module = importlib.import_module('echo_sync.controlled_media')
    return module.echo_speak(text, ctx)


def _load_fixture(name):
    path = os.path.join(os.path.dirname(__file__), 'fixtures', name)
    with open(path, encoding='utf-8') as fh:
        return json.load(fh)


def test_e869_liquid_term_silence():
    """Owner's acceptance (tests/test_g3_matrix.py::test_dev, scene liquid, after E85.s2 rollback):
    the full stable term produces no answer plan and no speech output; the bare volatile word still plans."""
    ctx = _load_fixture('c2076_liquid.json')
    assert _route_need('коэффициент текущей ликвидности', ctx) is None
    assert _echo_speak('коэффициент текущей ликвидности', ctx) == ''
    assert _route_need('текущий курс', ctx) is not None


def test_no_token_substring_false_positive():
    """Property check (echo_sync/tests/test_stable_terms.py::test_no_token_substring_false_positive):
    for every stable term, no individual token of that term alone suppresses the plan when the full term is not matched."""
    ctx = {'state': 'liquid', 'scene': 'c2076'}
    for term in STABLE_TERMS:
        tokens = term.split()
        for token in tokens:
            assert _route_need(token, ctx) is not None, token
        assert _route_need(term, ctx) is None
