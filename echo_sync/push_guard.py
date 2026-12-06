"""Guard that masks raw secrets (passwords, tokens) from log/scan output."""
import re

_PASSWORD_KEY_RE = re.compile(r'(\bpassword\s*=\s*)\S+', re.IGNORECASE)
_SECRET_VALUE_RE = re.compile(r'(\b(?:password|passwd|pwd|secret|token|api_key|apikey)\s*=\s*)\S+', re.IGNORECASE)

PLACEHOLDER = "***REDACTED***"


def mask(text):
    """Replace secret values in *text* with the redaction placeholder."""
    if not isinstance(text, str):
        return text
    return _SECRET_VALUE_RE.sub(r'\1' + PLACEHOLDER, text)


def scan(text):
    """Scan (and mask) a line of output; returns the masked line."""
    return mask(text)
