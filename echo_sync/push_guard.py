"""Guard that masks raw secrets (passwords, tokens) from log/scan output."""
import re

_SECRET_VALUE_RE = re.compile(r'(\b(?:password|passwd|pwd|secret|token|api_key|apikey)\s*=\s*)\S+', re.IGNORECASE)
_COLON_SECRET_RE = re.compile(r'(\b(?:token|api_key|apikey|password|passwd|pwd|secret)\s*:\s*)\S+', re.IGNORECASE)
_BARE_TOKEN_RES = [
    (re.compile(r'(ghp_[A-Za-z0-9]{20,})'), 1),
    (re.compile(r'(sk-[A-Za-z0-9]{20,})'), 1),
    (re.compile(r'(Bearer\s+)([A-Za-z0-9]{20,})', re.IGNORECASE), 2),
    (re.compile(r'(AKIA[0-9A-Z]{16})'), 1),
    (re.compile(r'(ASIA[0-9A-Z]{16})'), 1),
    (re.compile(r'(eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+)'), 1),
]

PLACEHOLDER = "***REDACTED***"


def mask(text):
    """Replace secret values in *text* with the redaction placeholder."""
    if not isinstance(text, str):
        return text
    text = _SECRET_VALUE_RE.sub(r'\1' + PLACEHOLDER, text)
    text = _COLON_SECRET_RE.sub(r'\1' + PLACEHOLDER, text)
    for pattern, group in _BARE_TOKEN_RES:
        text = pattern.sub(lambda m: m.group(0)[:m.start(group) - m.start(0)] + PLACEHOLDER + m.group(0)[m.end(group) - m.start(0):], text)
    return text


def scan(text):
    """Scan (and mask) a line of output; returns the masked line."""
    return mask(text)
