"""ROW-E35.1 (H6.2): an interrupted/rejected plan stays halted - no stale auto-resumption.

An old plan may only return if no newer answer exists, the chunk age is strictly
< 30s, and the listener was actively positioned on it. Resumption is rejected when
the timestamp difference exceeds 30s or a newer answer arrived. Verified through the
real ``EchoEngine`` (SQLite state + ``resume_entry``), not a stub.
"""
import json
import os
import tempfile
import time

import pytest

from echo_sync.engine import EchoEngine


def _make_engine(settings=None):
    path = os.path.join(tempfile.mkdtemp(), 's.db')
    return EchoEngine(path, generate=lambda *a, **k: 'answer', settings=settings)


def _seed_state(engine, session_id, entries, *, revision=1, chunk_index=0, completed=True):
    """Write a valid stored state (passes ``_damage``) straight into the db."""
    state = {
        'schema': 2, 'revision': revision, 'question': 'вопрос', 'answer': 'ответ',
        'chunks': ['ответ'], 'chunk_index': chunk_index, 'completed': completed,
        'pending_turn': None, 'history': entries,
    }
    with engine._db() as db:
        db.execute('INSERT OR REPLACE INTO sessions VALUES (?,?)',
                   (session_id, json.dumps(state, ensure_ascii=False)))
    return state


def _entry(question, answer, at, status='interrupted', chunks=None, spoken=0):
    return {'question': question, 'answer': answer, 'at': at, 'status': status,
            'chunks': chunks or [answer], 'spoken': spoken}


def test_plan_does_not_resume_after_job_reject():
    now = time.time()
    engine = _make_engine(settings={'resume_window_s': 36 * 3600})
    sid = 's1'

    # An interrupted entry older than the 30s chunk-age window ...
    old_at = now - 31.0
    entries = [
        _entry('q_old', 'старый ответ', old_at, status='interrupted', chunks=['старый ответ'], spoken=0),
        # ... with a NEWER answer published after it.
        _entry('q_new', 'новый ответ', now, status='complete', chunks=['новый ответ'], spoken=1),
    ]
    _seed_state(engine, sid, entries, revision=2, chunk_index=0, completed=True)

    # No explicit continue: the stale plan must NOT be resumed.
    assert engine.resume_entry(sid, 0, explicit=False) is None, \
        'stale plan (>30s, newer answer present) resumed without an explicit continue'

    # A fresh entry (<30s), no newer answer, listener positioned: may resume.
    fresh_at = now - 1.0
    fresh_entries = [_entry('q_fresh', 'свежий ответ', fresh_at, status='interrupted',
                            chunks=['свежий ответ', 'часть два'], spoken=0)]
    _seed_state(engine, sid, fresh_entries, revision=1, chunk_index=0, completed=False)
    reply = engine.resume_entry(sid, 0, explicit=False)
    assert reply is not None and reply != 'NO_REPLY', \
        'eligible fresh plan (<30s, no newer answer) wrongly kept halted'


def test_plan_rejects_on_timestamp_difference_over_30s():
    now = time.time()
    engine = _make_engine(settings={'resume_window_s': 36 * 3600})
    sid = 's2'

    # Chunk age just over the 30s boundary, no newer answer: must stay halted.
    entries = [_entry('q', 'ответ', now - 30.1, status='interrupted', chunks=['ответ'], spoken=0)]
    _seed_state(engine, sid, entries, revision=1, chunk_index=0, completed=False)
    assert engine.resume_entry(sid, 0, explicit=False) is None, \
        'plan resumed when timestamp difference exceeded 30s'

    # Chunk age strictly under 30s, no newer answer: may resume.
    entries = [_entry('q', 'ответ', now - 29.9, status='interrupted', chunks=['ответ'], spoken=0)]
    _seed_state(engine, sid, entries, revision=1, chunk_index=0, completed=False)
    assert engine.resume_entry(sid, 0, explicit=False) is not None, \
        'plan (<30s, no newer answer) wrongly rejected'
