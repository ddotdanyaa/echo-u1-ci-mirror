"""ROW-E36.3.r1: the greeting is casual (``Hey``) and the replay of a saved JSON
keeps it. The check of the card runs against the real project code
(``echo_sync.instant`` / ``echo_sync.textutil``) and is red until the code fix
lands, green after it."""
import json
from pathlib import Path

import pytest

from echo_sync.textutil import normalize


def _greeting_word(text):
    words = normalize(text).split()
    return words[0] if words else ""


def test_replay_saved_json_e36(tmp_path):
    """A saved bank row whose answer opens with the casual greeting keeps it when
    the index replays the JSON: ``Instant.lookup`` returns a ``Hit`` whose
    ``answer`` starts with ``Hey`` (not ``Hello``)."""
    from echo_sync.instant import Instant, clean_entry

    bank_file = tmp_path / "bank.json"
    row = {
        "id": "e36",
        "q": "как поздороваться",
        "answer": "Hey, просто скажи привет.",
        "core": "Hey",
        "trust": "Д",
    }
    bank_file.write_text(json.dumps([row]), encoding="utf-8")

    rows = [clean_entry(row)] if clean_entry(row) else []
    index = Instant(rows)
    hit = index.lookup("как поздороваться")

    assert hit is not None, "the bank row must be matched"
    assert _greeting_word(hit.answer) == "Hey", f"expected the casual greeting 'Hey', got {hit.answer!r}"
