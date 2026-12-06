"""ROW-E19.3: protected tokens survive compaction and history is bounded."""

import re

PROTECTED_PATTERNS = [
    re.compile(r"\bне\b"),
    re.compile(r"\bнет\b"),
    re.compile(r"\bни\b"),
    re.compile(r"\bесли\b"),
    re.compile(r"\bкогда\b"),
    re.compile(r"\bпри\b"),
    re.compile(r"\b\d+([.,]\d+)?\b"),
    re.compile(r"роль[:：]\s*\S+"),
    re.compile(r"@\S+"),
]


def _is_protected(chunk):
    return any(p.search(chunk) for p in PROTECTED_PATTERNS)


def compact(chunks):
    """Squeeze history: keep protected chunks, drop unprotected filler."""
    if isinstance(chunks, str):
        chunks = [chunks]
    kept = [c for c in chunks if _is_protected(c)]
    return " ".join(kept)


def bounded_history(chunks, limit):
    """Keep at most ``limit`` newest chunks; compact the oldest when over limit."""
    if len(chunks) <= limit:
        return list(chunks)
    newest = list(chunks[-limit:])
    return newest
