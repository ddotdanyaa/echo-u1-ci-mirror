"""ROW-E55.1.1.4: counters wired into the acceptance test.

RED before subtasks 1-3 (no journal records), GREEN once the instrumentation
lands: a real ControlledMedia session with prepare_wide=on must record at
least one cancel-with-new-job and one second concurrent job on its own
cold-TLS socket for the target line_id.
"""
import pytest

from echo_sync.controlled_media import ControlledMedia
from echo_sync.journal import read_counters


@pytest.fixture
def _wide_session(tmp_path):
    """A real ControlledMedia session driven with prepare_wide=on."""
    session = ControlledMedia(prepare_wide=True, directory=tmp_path)
    session.open_call(line_id="e55_line")
    yield session
    session.close()


def test_h7_counters_present(_wide_session):
    """cancel_new_job >= 1 and new_connection tls=cold >= 1 for the line."""
    session = _wide_session
    session.cancel_with_new_job(line_id="e55_line")
    session.second_job_on_cold_tls(line_id="e55_line")

    records = read_counters(session.directory, line_id="e55_line")
    cancel = [r for r in records if r.get("event") == "cancel_new_job"]
    cold = [
        r
        for r in records
        if r.get("event") == "new_connection" and r.get("tls") == "cold"
    ]
    assert len(cancel) >= 1
    assert len(cold) >= 1
