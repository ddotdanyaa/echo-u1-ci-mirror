"""Volatility classifier behind route_need (dd54d941)."""
import unicodedata

from .stable_terms import STABLE_TERMS

VOLATILITY_TOKENS = frozenset({'текущий'})


def _tokenize(text):
    return text.split()


def route_need(term, ctx):
    """Return a plan for volatile terms, or None (ECHO silent) for stable terms."""
    norm = unicodedata.normalize('NFC', term).casefold()
    for stable in STABLE_TERMS:
        if stable in norm:
            return None
    for token in _tokenize(norm):
        if token in VOLATILITY_TOKENS:
            return {'plan': 'volatility'}
    return None
