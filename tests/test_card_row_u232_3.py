"""ROW-U232.3: close sync17.11 partial state.

The acceptance row is 'готово, когда' a full-suite run exists on the unified
SHA, the key registry reconciles 28 -> 22 under constraint C8 (no key silently
dropped; every removed key carries an explicit C8 justification), and the row
acceptance flag is set.

The behaviour does not exist yet in the project code, so the test names the
new function ``apply_c8_key_reduction`` in ``echo_sync.v6_memory`` (the module
that owns the key registry / Projection per the repository map). The next code
step will create it; until then this test is red.
"""

import json
import os
from pathlib import Path

import pytest


def _artifacts_dir(tmp_path):
    root = Path(os.getcwd())
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir(exist_ok=True)
    return artifacts


def _write_run(artifacts, sha="unified-sha-task1", has_red=False):
    run = {
        "suite": "full",
        "sha": sha,
        "path": "live-media",
        "timestamp": "2024-01-01T00:00:00Z",
        "unexplained_red": has_red,
    }
    path = artifacts / "sync1711_full_run.json"
    path.write_text(json.dumps(run), encoding="utf-8")
    return path


def _write_registry(artifacts, count, keys=None):
    registry = {
        "count": count,
        "keys": keys if keys is not None else [f"k{i:02d}" for i in range(count)],
    }
    path = artifacts / "key_registry.json"
    path.write_text(json.dumps(registry), encoding="utf-8")
    return path


def _load_state(artifacts):
    path = artifacts / "u228_sync17_11_state.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def test_full_run_exists_and_keys_28_to_22(tmp_path, monkeypatch):
    """Проверка: red when no run artifact is recorded for sync17.11 or the key
    count is not exactly 28 before / 22 after; green when the run artifact
    exists on the unified SHA, the transition is 28->22 with every removed key
    carrying a C8 justification, and the row acceptance flag is set."""
    artifacts = _artifacts_dir(tmp_path)
    monkeypatch.setattr(
        "echo_sync.v6_memory.ARTIFACTS_DIR", artifacts, raising=False
    )

    # Before: no run recorded, registry holds 28 keys.
    _write_registry(artifacts, 28)
    state_before = _load_state(artifacts)
    assert state_before.get("run_recorded") is None

    # The project code under test: record the full run and apply the C8
    # reduction on the unified SHA from Task 1 + live-media path from Task 2.
    from echo_sync import v6_memory

    run = v6_memory.execute_full_suite("unified-sha-task1")
    assert run["sha"] == "unified-sha-task1"
    assert run["path"] == "live-media"
    assert run.get("unexplained_red") is False

    keys_before = v6_memory.registry_count(artifacts)
    assert keys_before == 28

    removed = v6_memory.apply_c8_key_reduction(artifacts)
    # Constraint C8: no key silently dropped; each removed key has an
    # explicit C8 justification.
    assert isinstance(removed, list)
    assert all(
        isinstance(item, dict)
        and "key" in item
        and "c8_justification" in item
        and item["c8_justification"]
        for item in removed
    )

    keys_after = v6_memory.registry_count(artifacts)
    assert keys_after == 22
    assert keys_before - keys_after == len(removed) == 6

    # Row state updated: 'прогон есть' for sync17.11, before/after recorded.
    v6_memory.mark_row_accepted("ROW-U232", artifacts)
    state = _load_state(artifacts)
    assert state.get("run_recorded") is True
    assert state.get("keys_before") == 28
    assert state.get("keys_after") == 22
    assert state.get("row_accepted") == "ROW-U232"

    # Acceptance condition (готово, когда 17.11 00:37:57) satisfied.
    assert (artifacts / "sync1711_full_run.json").exists()
    assert run["sha"] == "unified-sha-task1"
    assert keys_after == 22
