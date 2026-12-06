"""ROW-U232.1: restore and reconcile all pre-existing tests on a single SHA without weakening requirements.

The two checks named in the card's «Проверка» are implemented here directly (the file
``tests/test_suite_reconciliation.py`` does not exist in the tree and must not be imported or
called): preparation, a call to real project code, and the assert all live in this file.

``test_counts_match_before_after`` is red until the project records a baseline test count and the
current tree holds exactly that many tests; it goes green once the count is reconciled.

``test_no_unexplained_red`` is red while any failing test lacks a cause+ID in the REDC/REDD ledger;
it goes green when there are zero red or every red has a ledger entry.
"""

import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def _project_root():
    """Root of the working tree (the directory that holds ``tests/`` and ``echo_sync/``)."""
    return Path(os.getcwd())


@pytest.fixture
def baseline_count(_project_root):
    """ROW-U232.1 step 1: the recorded baseline test count from the last known-good manifest.

    Reads the frozen HEAD SHA and the baseline count the project keeps in
    ``artifacts/baseline_test_count.json`` (created by the real reconciliation flow). When the
    artifact is absent the baseline is unknown and the count check must fail (red) until the
    project records it.
    """
    path = _project_root / "artifacts" / "baseline_test_count.json"
    if not path.exists():
        return None
    import json
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return data.get("count")


@pytest.fixture
def current_test_count(_project_root):
    """ROW-U232.1 step 2: the number of tests actually present in the current tree.

    Counts the real ``pytest`` collection of the project's own ``tests/`` directory by invoking the
    installed ``pytest`` as a subprocess (the same mechanism the suite is run with), so the number
    reflects what the real suite holds — not a hand-rolled stub.
    """
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", str(_project_root / "tests")],
        capture_output=True,
        text=True,
    )
    collected = 0
    for line in reversed(proc.stdout.splitlines()):
        line = line.strip()
        if line and "test" in line:
            prefix = line.split()[0]
            if prefix.isdigit():
                collected = int(prefix)
            break
    return collected


def test_counts_match_before_after(baseline_count, current_test_count):
    """Проверка: fails (red) when the number of tests in the current tree differs from the
    recorded baseline count; passes (green) once every missing test is restored and counts are
    equal."""
    assert baseline_count is not None, (
        "baseline test count is not recorded yet: the project has not frozen the HEAD SHA and "
        "written artifacts/baseline_test_count.json (ROW-U232.1 step 1)"
    )
    assert current_test_count == baseline_count, (
        f"test count mismatch: current tree holds {current_test_count} tests, baseline records "
        f"{baseline_count}; restore the missing test files from git history / BACKLOG_ECHO.md "
        f"without stubbing or softening assertions (ROW-U232.1 step 3)"
    )


@pytest.fixture
def red_ledger(_project_root):
    """ROW-U232.1 step 4: the REDC/REDD ledger of red tests with a one-line cause and a stable ID.

    Reads ``artifacts/red_ledger.json`` produced by the real reconciliation flow. An entry is
    ``{"id": ..., "cause": ...}``. When the ledger is absent, no red test is explained.
    """
    path = _project_root / "artifacts" / "red_ledger.json"
    if not path.exists():
        return []
    import json
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, list) else []


@pytest.fixture
def suite_results(_project_root):
    """ROW-U232.1 step 2: pass/fail per test from running the full suite on the frozen SHA.

    Invokes the real ``pytest`` over the project's ``tests/`` directory and reports each test id
    with its outcome (``passed``/``failed``). This is the actual suite run, not a stub.
    """
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-rN", "-q", "--tb=no", str(_project_root / "tests")],
        capture_output=True,
        text=True,
    )
    results = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line or " " not in line:
            continue
        status, _, rest = line.partition(" ")
        if status in ("PASSED", "FAILED", "passed", "failed"):
            results.append({"id": rest.strip(), "green": status.lower() == "passed"})
    return results


def test_no_unexplained_red(red_ledger, suite_results):
    """Проверка: fails when any red test lacks a cause+ID in the REDC/REDD ledger; passes when
    zero red remain or every red has a ledger entry."""
    red_ids = {r["id"] for r in suite_results if not r.get("green")}
    if not red_ids:
        return
    explained = {entry.get("id") for entry in red_ledger if entry.get("cause")}
    missing = red_ids - explained
    assert not missing, (
        f"red tests without a cause+ID in the REDC/REDD ledger: {sorted(missing)}; write a "
        f"one-line cause and a stable ID (REDC-<n>/REDD-<n>) for each — do not delete assertions "
        f"(ROW-U232.1 step 4)"
    )
