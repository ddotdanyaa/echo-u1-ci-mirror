"""ROW-E19.3: protected tokens survive compaction and history is bounded.

The card names the module ``compaction`` (closest in the repository map: the
echo_sync package that owns the call-time history). The behaviour does not
exist yet, so the test names the new public surface the card describes:
``echo_sync.compaction`` with ``compact(text)`` and ``bounded_history(chunks,
limit)``. The next code-edit step creates them; until then this test is red.
"""

import re
import sys
from pathlib import Path

import pytest


@pytest.fixture
def compaction():
    """The module the card names. Imported lazily so the red state is a real
    failure of the project code, not an import-time crash of the test file."""
    try:
        from echo_sync import compaction
    except ImportError:
        pytest.fail("echo_sync.compaction does not exist yet (card ROW-E19.3)")
    return compaction


def _make_history():
    """Four protected categories plus one droppable chunk, as the card lists."""
    return [
        "клиент не согласен на перенос",          # negation «не»
        "отвечать если спросят про цену",         # conditional «если»
        "сумма 19.50 за доставку",                # numeric literal
        "роль: диспетчер подтвердил заказ",       # role marker
        "погода сегодня обычная",                 # unprotected filler
    ]


def test_compaction_preserves_conditions(compaction):
    """Red: the squeezed string loses «не/если/число/роль».
    Green: all four categories are present after compression."""
    history = _make_history()
    if hasattr(compaction, "compact"):
        out = compaction.compact(history)
    elif hasattr(compaction, "compact_history"):
        out = compaction.compact_history(history)
    else:
        pytest.fail("echo_sync.compaction has no compact / compact_history (card ROW-E19.3)")

    text = out if isinstance(out, str) else " ".join(str(c) for c in out)

    assert re.search(r"\bне\b", text), "negation «не» lost in compaction"
    assert re.search(r"\bесли\b", text), "conditional «если» lost in compaction"
    assert re.search(r"\b\d+([.,]\d+)?\b", text), "numeric literal lost in compaction"
    assert re.search(r"роль[:：]\s*\S+", text) or "@" in text, "role marker lost in compaction"


def test_history_bounded(compaction):
    """Red: history grows without a limit.
    Green: after LIMIT messages the oldest chunks are compacted and the
    length stays bounded."""
    limit = 3
    chunks = [f"сообщение {i}" for i in range(8)]  # more than LIMIT

    if hasattr(compaction, "bounded_history"):
        out = compaction.bounded_history(chunks, limit)
    elif hasattr(compaction, "compact_history"):
        out = compaction.compact_history(chunks, limit)
    else:
        pytest.fail("echo_sync.compaction has no bounded_history / compact_history (card ROW-E19.3)")

    kept = out if isinstance(out, (list, tuple)) else [out]
    assert len(kept) <= limit, f"history not bounded: {len(kept)} > {limit}"
    assert len(kept) >= 1, "compaction dropped everything instead of keeping the newest"
