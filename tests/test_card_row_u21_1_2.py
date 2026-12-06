"""ROW-U21.1.2: ``compute_state_shares`` in echo_sync/report_bank_quality.py.

Red before the code change (no module / no function), green after: shares
sum to 1.0 and match a hand-counted subset on a small per-question state
fixture (36 верно / 2 неверно out of 38 questions).
"""
import json
from pathlib import Path

import pytest


@pytest.fixture
def run_dir(tmp_path):
    """A small эталон fixture: 38 per-question state files, 36 ``верно`` and 2 ``неверно``."""
    states = ["верно"] * 36 + ["неверно"] * 2
    for i, state in enumerate(states):
        q_file = tmp_path / f"q_{i:03d}.json"
        q_file.write_text(json.dumps({"state": state}), encoding="utf-8")
    return tmp_path


def test_shares_sum_to_one_and_match_run(run_dir):
    from echo_sync import report_bank_quality

    shares = report_bank_quality.compute_state_shares(str(run_dir))

    assert isinstance(shares, dict)
    assert sum(shares.values()) == pytest.approx(1.0)
    assert shares.get("верно") == pytest.approx(36 / 38)
    assert shares.get("неверно") == pytest.approx(2 / 38)
    assert len(shares) == 2
