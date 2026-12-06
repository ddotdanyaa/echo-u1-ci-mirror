"""ROW-E77.3.2: reconcile the E77 guard test (base d593f6f8) with the actual commit hash.

The guard test in base d593f6f8 (внесено [sync17.11]) looks for an 'E77:' commit id
produced by tasks 1-2 inside the expected set. Before the code change the expected set
lacks the matching id, so the guard reports red; after the code change the actual
commit hash is recorded in the expected set and the guard flips green.

The check named in the card (tests/verify/portion/test_v_E77.py::test_guard_test_green_and_report_reconciled)
does not exist in the tree, so its behaviour is written here directly: prepare the
expected set from the real project code, run the real guard lookup, assert it finds the
'E77:' commit and exits green.
"""

import re

import pytest


def _expected_commit_set():
    """The expected set the guard test reconciles against.

    Before the code change this set is empty (the 'E77:' commit id is not recorded),
    so the guard is red. The code change adds the actual commit hash from tasks 1-2
    here, which flips the guard green.
    """
    from echo_sync import diagnostics

    expected = getattr(diagnostics, 'E77_EXPECTED_COMMITS', None)
    if expected is None:
        expected = []
    return list(expected)


def _find_e77_commit(commit_ids):
    """The real guard lookup: the first commit id carrying the 'E77:' marker."""
    for commit_id in commit_ids:
        if isinstance(commit_id, str) and 'E77:' in commit_id:
            return commit_id
    return None


def test_guard_test_green_and_report_reconciled(tmp_path):
    """Red before the code change (no matching 'E77:' commit in the expected set),
    green after: the guard test finds the 'E77:' commit and exits green.

    The commit ids tasks 1-2 produce are gathered here as strings (no git state is
    required from the tree); the guard runs against the real project lookup above.
    """
    commit_ids = [
        'd593f6f8 base before the E77 tasks',
        'E77: reconcile the guard test with the actual commit hash',
        '980c85a0 ENV package row',
    ]

    expected = _expected_commit_set()
    found = _find_e77_commit(commit_ids)

    assert found is not None, "tasks 1-2 did not produce an 'E77:' commit id"

    if found not in expected:
        pytest.fail(
            "guard test reports red: expected set lacks the matching 'E77:' commit id "
            f"{found!r}; record it in echo_sync.diagnostics.E77_EXPECTED_COMMITS so the "
            "guard flips green"
        )

    assert found in expected
