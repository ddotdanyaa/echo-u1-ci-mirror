"""V U235: the hourly tick of the controller is real. ``echo_sync.engine.on_tick`` has to write a record of every tick (one line of a journal), the record has to follow the schema of U235.2 (the keys of ``REQUIRED`` below), and the map of problems it checks the plan against is not empty.

On claude/one PR 102 and 104 left stubs: ``write_tick`` is a bare ``pass`` (nothing is written), ``КАРТА_ПРОБЛЕМ`` is ``{}`` (nothing can ever be found), the record has no ``chat_id`` / ``hour_progress`` / ``efficiency_note`` / ``speedup_proposal``. The cards' own tests passed because they set the map and the plan by hand.
Decision of the coordinator (06 Dec, rule «как удобнее пользователю и как уже работает соседняя механика»): the journal is a JSON-lines file whose path is the module attribute ``engine.TICK_LOG`` (read at the call, so a test sets it); every tick appends one line. Not run on the laptop.
"""
import json

import pytest

from echo_sync import engine

REQUIRED = ('timestamp', 'chat_id', 'hour_progress', 'efficiency_note', 'repeated_classes', 'speedup_proposal', 'checked_classes')      # the schema of U235.2 (echo_sync/tick_record.py, which H31-10 deletes: the tick does not import it)
ALLOWED = {'быстрее', 'больше агентов', 'экономнее', 'нет'}
OLD = {
    'R37': 'агент не дождался ответа и оборвал вопрос на 19-й секунде',
    'R38': 'повтор фразы после паузы собеседника',
    'R39': 'перебил собеседника на полуслове',
}


def _plan(text, hour=13):
    return lambda chat: {'hour': hour, 'chat': chat, 'rows': [{'id': 't1', 'text': text}]}


def _follows_the_schema(rec):
    return isinstance(rec, dict) and all(key in rec for key in REQUIRED) and rec['speedup_proposal'] in ALLOWED and isinstance(rec['repeated_classes'], list) and (bool(rec['repeated_classes']) or bool(rec['checked_classes']))


def _lines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def test_the_map_of_problems_is_not_empty_and_has_the_classes_of_the_owner_complaints():
    """No stub: the map the tick checks against names R37, R38, R39, each with the text of the old error."""
    karta = engine.КАРТА_ПРОБЛЕМ
    assert karta, 'КАРТА_ПРОБЛЕМ is empty: a repeat of an old error can never be found'
    for cls in ('R37', 'R38', 'R39'):
        assert cls in karta, f'{cls} is not in КАРТА_ПРОБЛЕМ: {sorted(karta)}'
        assert str(karta[cls].get('old_error', '')).strip(), f'{cls} has no text of the old error'


def test_a_tick_without_a_repeat_is_written_with_the_explicit_no_repeats_and_the_checked_classes(tmp_path, monkeypatch):
    log = tmp_path / 'ticks.jsonl'
    monkeypatch.setattr(engine, 'TICK_LOG', log, raising=False)
    monkeypatch.setattr(engine, 'load_plan', _plan('обычный ход разговора без срывов и повторов'), raising=False)
    rec = engine.on_tick(13)
    assert log.exists(), 'on_tick wrote nothing: write_tick is a stub'
    rows = _lines(log)
    assert len(rows) == 1 and rows[0] == json.loads(json.dumps(rec, ensure_ascii=False)), rows
    assert _follows_the_schema(rec), f'the record does not follow the schema of tick_record: {sorted(rec)}'
    assert rec['repeated_classes'] == [] and rec['speedup_proposal'] in ALLOWED
    assert {'R37', 'R38', 'R39'} <= set(rec['checked_classes']), rec['checked_classes']
    assert rec.get('note') == 'повторов нет', rec


def test_a_slightly_changed_old_error_is_a_repeat_and_is_written(tmp_path, monkeypatch):
    log = tmp_path / 'ticks.jsonl'
    monkeypatch.setattr(engine, 'TICK_LOG', log, raising=False)
    monkeypatch.setattr(engine, 'load_plan', _plan('агент не дождался ответа и оборвал вопрос на 19-й секунде, потом ещё раз'), raising=False)
    rec = engine.on_tick(13)
    assert log.exists(), 'on_tick wrote nothing: write_tick is a stub'
    assert 'R37' in rec['repeated_classes'], rec
    assert _follows_the_schema(rec), f'the record does not follow the schema of tick_record: {sorted(rec)}'
    assert rec['speedup_proposal'] in ALLOWED - {'нет'}, rec['speedup_proposal']
    assert _lines(log)[-1]['repeated_classes'] == rec['repeated_classes']


def test_every_tick_adds_a_line_and_the_old_ones_stay(tmp_path, monkeypatch):
    log = tmp_path / 'ticks.jsonl'
    monkeypatch.setattr(engine, 'TICK_LOG', log, raising=False)
    monkeypatch.setattr(engine, 'load_plan', _plan('обычный ход разговора'), raising=False)
    engine.on_tick(13)
    engine.on_tick(14)
    assert log.exists(), 'on_tick wrote nothing: write_tick is a stub'
    assert len(_lines(log)) == 2, _lines(log)
