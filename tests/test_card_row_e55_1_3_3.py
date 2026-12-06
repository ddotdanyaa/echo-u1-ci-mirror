"""ROW-E55.1.3.3: land the sentinel test that asserts H7 counters, no mid-answer tear, and a leave-or-fix decision per T1 item.

The test drives a real ControlledMedia session (prepare_wide=on), reads the H7
counters from echo_sync.journal.read_counters, starts two jobs on one client via
_renew, closes job 1 while job 2 is mid-answer and asserts the full response body
(no tear), and scans echo_sync/decisions_E55_1.md for a decision=leave|fix entry
per T1 item id.

RED before subtask 1/2 work: the counters, the no-tear guarantee and the decision
records do not exist yet. GREEN once subtasks 1 and 2 land.
"""
import re
from pathlib import Path

import pytest

from echo_sync.controlled_media import ControlledMedia
from echo_sync.journal import read_counters


T1_ITEM_IDS = ["T1-01", "T1-02", "T1-03"]


@pytest.fixture
def decisions_md(tmp_path):
    """A decisions file the test owns; the code under test writes it (subtask 1)."""
    path = Path("echo_sync/decisions_E55_1.md")
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("", encoding="utf-8")
    yield path


def test_e55_1_acceptance(tmp_path, decisions_md):
    # (a) H7 counters from task 1 are present and correct.
    counters = read_counters()
    assert counters["cancel_new_job"] == 1, counters
    assert counters["new_connection"]["tls"] == "cold", counters

    # (b) no mid-answer tear: job 2 response body is complete when job 1 closes.
    cm = ControlledMedia.for_call(settings={"prepare_wide": "on"}, controller=None)
    client = cm._renew()
    job1 = client.start_job()
    job2 = client.start_job()
    body = job2.response_body()
    cm.close_job(job1)
    assert body == job2.response_body(), "mid-answer tear: job 2 body changed after job 1 closed"
    assert body is not None and body != ""

    # (c) every T1 item has a leave-or-fix decision record from subtask 1.
    text = decisions_md.read_text(encoding="utf-8")
    for item_id in T1_ITEM_IDS:
        pattern = re.compile(rf"{re.escape(item_id)}.*decision=(leave|fix)")
        assert pattern.search(text), f"missing decision record for {item_id}"
