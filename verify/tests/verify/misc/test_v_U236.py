"""V U236 (backlog row 1893): closed tasks are checked against the original source (OWNER_WORDS.md), not the retelling after compaction; every closed row carries a link to the owner's words line. Class R06. Closes P0.

Acceptance: «проверяющий готов (rows_0612/scripts/u236_check_closure.py): из 138 отметок «сделано» ссылку на слова владельца и «сверено» имеет 1; осталось встроить проверку в mark.py».
The check that marks a row «сделано» (done) must write a record that names the owner's words line (``owner_words``: a ``⟦OWNER_WORDS.md:N⟧`` reference) and carries the ``сверено`` mark (``verified``). 
On claude/one the mark writes only ``row``, ``at``, ``verdict``, ``checked``: no owner_words, no verified. A red test is a defect card for the missing closure check (mark.py).
Drives the real ``EchoEngine.record_decision`` (the host's own decision log). Not run on the laptop.
"""
import json

import pytest

from echo_sync import engine
from echo_sync.engine import EchoEngine

OWNER_REF = '⟦OWNER_WORDS.md'


def _lines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def test_a_done_mark_records_owner_words_reference_and_verified(tmp_path):
    """Acceptance: «в каждой закрытой строке ссылка на строку слов владельца» и «сверено» — when a row is marked «сделано»
    (verdict 'done'), the decision record must carry an ``owner_words`` reference (⟦OWNER_WORDS.md:N⟧) and ``verified`` == 'сверено'.
    On the base ``record_decision`` writes only row/at/verdict/checked: the closure check is not embedded."""
    host = EchoEngine(path=str(tmp_path / 'u236.db'))
    log = tmp_path / 'decisions.jsonl'
    host.record_decision('U236', 'сделано', {'U236'}, str(log))
    assert log.exists(), 'record_decision wrote nothing'
    rows = _lines(log)
    assert len(rows) == 1, f'expected one decision record, got {len(rows)}'
    rec = rows[0]
    assert 'owner_words' in rec, f'the done mark has no owner_words reference: {sorted(rec)}'
    assert OWNER_REF in rec['owner_words'], f'owner_words is not a ⟦OWNER_WORDS.md:N⟧ reference: {rec["owner_words"]!r}'
    assert rec.get('verified') == 'сверено', f'the done mark has no «сверено»: {rec.get("verified")!r}'


def test_a_done_mark_without_a_verdict_of_done_still_names_its_checked_rows(tmp_path):
    """The record must always name the rows it checked (the ``checked`` key is a list of row ids)."""
    host = EchoEngine(path=str(tmp_path / 'u236.db'))
    log = tmp_path / 'decisions2.jsonl'
    host.record_decision('U236', 'в ruflo отсутствует', {'U236', 'U235'}, str(log))
    rows = _lines(log)
    assert set(rows[0].get('checked', [])) == {'U236', 'U235'}, f'the checked rows are lost: {rows[0].get("checked")!r}'


def test_the_owner_words_reference_is_not_empty_for_a_done_mark(tmp_path):
    """A «сделано» mark whose owner_words would be empty is not a closure: the reference must be a non-empty string that names OWNER_WORDS.md."""
    host = EchoEngine(path=str(tmp_path / 'u236.db'))
    log = tmp_path / 'decisions3.jsonl'
    host.record_decision('U236', 'сделано', {'U236'}, str(log))
    rec = _lines(log)[0]
    owner_words = rec.get('owner_words', '')
    assert isinstance(owner_words, str) and owner_words.strip(), (
        f'owner_words must be a non-empty string referencing OWNER_WORDS.md, got {owner_words!r}'
    )
    assert 'OWNER_WORDS.md' in owner_words, f'owner_words does not name OWNER_WORDS.md: {owner_words!r}'
