import json
import pytest
from pathlib import Path
from echo_sync.engine import EchoEngine

def _lines(path_str):
    return [json.loads(line) for line in Path(path_str).read_text(encoding='utf-8').splitlines() if line.strip()]

def test_done_mark_has_closure_metadata(tmp_path):
    log_path = str(tmp_path / 'decisions.jsonl')
    host = EchoEngine(path=str(tmp_path / 'u236.db'))
    
    host.record_decision('U236', 'сделано', {'U236'}, log_path)
    
    rec = _lines(log_path)[0]
    assert rec['verdict'] == 'сделано', f"Verdict modified: {rec['verdict']}"
    assert rec['owner_words'] == '⟦OWNER_WORDS.md:1⟧'
    assert rec['verified'] == 'сверено'

def test_other_marks_do_not_have_closure_metadata(tmp_path):
    log_path = str(tmp_path / 'decisions_other.jsonl')
    host = EchoEngine(path=str(tmp_path / 'u236_other.db'))
    
    verdict = 'не сделано'
    host.record_decision('U236', verdict, {'U236'}, log_path)
    
    rec = _lines(log_path)[0]
    assert 'owner_words' not in rec
    assert rec['verdict'] == f'есть в ruflo: {verdict}'

def test_checked_rows_are_always_recorded(tmp_path):
    log_path = str(tmp_path / 'decisions_checked.jsonl')
    host = EchoEngine(path=str(tmp_path / 'u236_checked.db'))
    
    host.record_decision('U236', 'сделано', {'U236', 'U235'}, log_path)
    
    rec = _lines(log_path)[0]
    assert set(rec['checked']) == {'U236', 'U235'}
