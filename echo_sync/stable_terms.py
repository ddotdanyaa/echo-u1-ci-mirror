"""Stable-term allowlist (dd54d941): exact multi-word terms that are NOT volatility questions."""
import unicodedata

STABLE_TERMS = frozenset({
    unicodedata.normalize('NFC', 'коэффициент текущей ликвидности').casefold(),
})
