"""ROW-E869.2: the stable term 'коэффициент текущей ликвидности' is not a volatility question.

The real classifier behind route_need (dd54d941) must treat the exact multi-word term as a
stable-data question: no answer plan is built and ECHO stays silent, while the bare word
'текущий' inside this term must not itself be treated as a volatility trigger.
"""
import importlib
import unicodedata

import pytest


def _norm(text):
    return unicodedata.normalize('NFC', text).casefold()


def _route_need():
    """The real route_need classifier the card names (dd54d941)."""
    mod = importlib.import_module('echo_sync.volatility')
    return mod.route_need


def _stable_terms():
    mod = importlib.import_module('echo_sync.stable_terms')
    return mod.STABLE_TERMS


def test_exact_term_is_not_volatility():
    """route_need('коэффициент текущей ликвидности', ctx) is None (ECHO silent),
    and route_need('текущий курс', ctx) still returns a plan (bare 'текущий' outside the term is volatile)."""
    route_need = _route_need()
    stable_terms = _stable_terms()

    assert _norm('коэффициент текущей ликвидности') in stable_terms

    ctx = {'kind': 'question'}

    # The allowlisted exact term: no plan, ECHO silent.
    assert route_need('коэффициент текущей ликвидности', ctx) is None

    # The bare word 'текущий' outside the term is still a volatility trigger.
    assert route_need('текущий курс', ctx) is not None

    # The substring 'текущий' inside the allowlisted term must not fire the per-token scan.
    assert route_need('какой коэффициент текущей ликвидности', ctx) is None
