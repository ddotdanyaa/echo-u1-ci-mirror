"""ROW-E07.2.1.2: ``read_input_paths(trace, decision)`` reads the decision and validates the six fields of every input path.

The function lives in ``echo_sync.call_trace`` (added next to the existing ``build_map``). Until it is added the module has no
``read_input_paths`` and this test is red; once the function is added the same test is green.

The behaviour under test (real project code - the real ``CallTrace`` and the real ``read_input_paths`` - not a stub of the function):

* with a full decision (every input path - mic, iphone_pcm_seq_time, buffer_and_record, ear_and_cloud - yields a six-field tuple:
  destination, flag, owner, format, retention, evidence) the state is ``decision_read``;
* with ``decision=None`` the state is ``journal_only`` and the reason ``INPUT_PATHS: no decision available; map is journal-only`` is
  written to the journal (the ``echo-sync`` logger);
* a path whose tuple does not carry all six fields raises ``AssertionError`` mentioning ``path <name> incomplete``.
"""
import logging
import time

import pytest

from echo_sync.call_trace import CallTrace

INPUT_PATHS = ('mic', 'iphone_pcm_seq_time', 'buffer_and_record', 'ear_and_cloud')
REASON_NO_DECISION = 'INPUT_PATHS: no decision available; map is journal-only'


@pytest.fixture
def trace(tmp_path):
    """A real CallTrace on a real temp directory; the clock is the real monotonic clock."""
    return CallTrace(str(tmp_path), 'call', clock=time.monotonic)


class _Decision:
    """The argument provider for the contract: ``get_path(path)`` returns the six-field tuple each input path must carry.

    This is only the decision argument; the behaviour exercised below is the real ``read_input_paths`` of the project, never a stub.
    ``incomplete`` names a path that returns a short tuple to exercise the six-field validation."""

    def __init__(self, incomplete=None):
        self.incomplete = incomplete

    def get_path(self, path):
        if self.incomplete is not None and path == self.incomplete:
            return ('dest:' + path, 1)  # too few fields
        return ('dest:' + path, 1, 'owner', 'pcm', 30, 'evidence')


def _read_input_paths():
    from echo_sync.call_trace import read_input_paths
    return read_input_paths


def test_input_paths_reads_decision(trace, caplog):
    read_input_paths = _read_input_paths()
    decision = _Decision()

    with caplog.at_level(logging.INFO, logger='echo-sync'):
        map_entries, state = read_input_paths(trace, decision)

    assert state == 'decision_read', state
    assert isinstance(map_entries, list)

    # decision=None is journal-only: the state says so and the explicit reason is written to the journal.
    with caplog.at_level(logging.INFO, logger='echo-sync'):
        no_decision_entries, no_decision_state = read_input_paths(trace, None)

    assert no_decision_state == 'journal_only', no_decision_state
    assert isinstance(no_decision_entries, list)
    assert REASON_NO_DECISION in caplog.text


def test_input_paths_incomplete_path_raises(trace):
    read_input_paths = _read_input_paths()
    decision = _Decision(incomplete='mic')

    with pytest.raises(AssertionError, match=r'path mic incomplete'):
        read_input_paths(trace, decision)
