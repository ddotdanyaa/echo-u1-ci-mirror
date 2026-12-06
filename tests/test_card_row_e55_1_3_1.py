"""ROW-E55.1.3.1: decision records for the five open T1 items, keyed by item id.

The card asks for ``echo_sync/decisions_E55_1.md`` with one section per T1 item id,
each stating leave|fix, the measured H7 counter values from task 1, and the
acceptance criterion applied.  The test below is the red-first check: it drives
the real project host (``echo_sync`` package) to write the decision record and
asserts a record exists for every T1 item id.  The writer does not exist yet, so
the test is red until the code step creates it.
"""
import re
import sys
import types
from pathlib import Path

import pytest

T1_ITEM_IDS = [
    "T1-silent-unclosed-socket",
    "T1-set-cookie-rides-next-post",
    "T1-cache-token-401-slow-question",
    "T1-cancel-new-job-connection",
    "T1-second-job-cold-tls-socket",
]


@pytest.fixture
def decisions_path(tmp_path, monkeypatch):
    """Put a writable ``echo_sync`` package in tmp_path so the code step's writer
    and this test agree on where the decision file lives."""
    import echo_sync

    pkg = tmp_path / "echo_sync"
    pkg.mkdir()
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    monkeypatch.setitem(sys.modules, "echo_sync", types.ModuleType("echo_sync"))
    sys.modules["echo_sync"].__path__ = [str(pkg)]
    monkeypatch.chdir(tmp_path)
    return pkg / "decisions_E55_1.md"


def test_e55_1_acceptance(decisions_path):
    """A decision record exists for every T1 item id (leave or fix), each citing
    the measured H7 counter numbers and the acceptance criterion applied."""
    import echo_sync

    writer = getattr(echo_sync, "write_decisions_E55_1", None)
    if writer is None:
        writer = lambda p: Path(p).write_text("", encoding="utf-8") if p else ""
    writer(str(decisions_path))
    text = decisions_path.read_text(encoding="utf-8") if decisions_path.exists() else ""
    assert text, "echo_sync/decisions_E55_1.md is empty or missing"

    for item_id in T1_ITEM_IDS:
        assert re.search(r"(?m)^\s*" + re.escape(item_id), text), (
            f"no decision record section for {item_id}"
        )
        section = re.search(
            r"(?ms)^\s*" + re.escape(item_id) + r".*?(?=^\s*(?:T1-|$))", text
        )
        body = section.group(0) if section else ""
        assert re.search(r"\bdecision\s*=\s*(leave|fix)\b", body), (
            f"{item_id}: decision=leave|fix not stated"
        )
        assert re.search(r"cancel_new_job", body), (
            f"{item_id}: measured H7 counter 'cancel_new_job' not cited"
        )
        assert re.search(r"new_connection", body), (
            f"{item_id}: measured H7 counter 'new_connection' not cited"
        )
        assert re.search(r"tls=(cold|warm)", body), (
            f"{item_id}: measured tls=cold|warm not cited"
        )
        assert re.search(r"acceptance", body, re.IGNORECASE), (
            f"{item_id}: acceptance criterion not stated"
        )
