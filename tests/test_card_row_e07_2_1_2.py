"""ROW-E07.2.1.2: read_input_paths subscribes the INPUT_PATHS journal to the decision and validates the six fields of each input path.

Before the code change this is red (a passed decision still yields 'journal_only' and the path fields are not validated);
after the change it is green: a full decision yields 'decision_read', decision=None yields 'journal_only' with the reason written to the journal.
"""
import logging

import pytest

from echo_sync import call_trace


class _FakeDecision:
    """A decision that hands back a six-field tuple for each named input path."""

    def __init__(self, paths):
        self.paths = dict(paths)

    def get_path(self, path):
        return self.paths.get(path)


def _full_decision():
    return _FakeDecision({
        'mic': ('sapi_pcm', True, 'ear', 'pcm', 30, 'cue frame'),
        'iphone_pcm_seq_time': ('buffer_write', True, 'host', 'seq_time', 30, 'provider frame'),
        'buffer_and_record': ('ear_cloud', True, 'cloud', 'text', 30, 'ready marker'),
        'ear_and_cloud': ('decision', True, 'controller', 'line', 30, 'decision log'),
    })


def test_input_paths_reads_decision(tmp_path, monkeypatch):
    """A passed full decision is read and validated ('decision_read'); decision=None is journal-only with a logged reason."""
    trace = call_trace.CallTrace(str(tmp_path), 'call07', clock=lambda: 0.0)
    assert trace.open() is True

    logger = logging.getLogger('echo-sync')
    records = []

    class _Capture(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())

    cap = _Capture()
    logger.addHandler(cap)
    try:
        entries, verdict = call_trace.read_input_paths(trace, _full_decision())
        assert verdict == 'decision_read'
        assert isinstance(entries, list)

        entries_none, verdict_none = call_trace.read_input_paths(trace, None)
        assert verdict_none == 'journal_only'
        assert any('INPUT_PATHS: no decision available; map is journal-only' in line for line in records)

        # an incomplete path (fewer than six fields) must fail the validation
        bad = _FakeDecision({'mic': ('sapi_pcm', True), 'iphone_pcm_seq_time': ('buffer_write', True, 'host', 'seq_time', 30, 'provider frame'),
                             'buffer_and_record': ('ear_cloud', True, 'cloud', 'text', 30, 'ready marker'),
                             'ear_and_cloud': ('decision', True, 'controller', 'line', 30, 'decision log')})
        with pytest.raises(AssertionError, match='path mic incomplete'):
            call_trace.read_input_paths(trace, bad)
    finally:
        logger.removeHandler(cap)
        trace.close()
