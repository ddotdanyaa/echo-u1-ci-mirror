import hashlib
import json
import pytest
from pathlib import Path

from echo_sync.checker import freeze_checker, recalc_corpus

EXPECTED_CHECKER_ID = "cdb5b6559b97a246"


@pytest.fixture
def workspace(tmp_path):
    ws_dir = tmp_path / "ws"
    ws_dir.mkdir()

    scripts_dir = ws_dir / "scripts"
    scripts_dir.mkdir()
    engine_file = scripts_dir / "scenario_engine.py"
    engine_content = b"print('scenario_engine v1')"
    engine_file.write_bytes(engine_content)

    raw_file = ws_dir / "raw_numbers.json"
    raw_content = b'{"raw": [10, 20, 30]}'
    raw_file.write_bytes(raw_content)

    summary_file = ws_dir / "SUMMARY.md"
    summary_content = "# Summary\nPrevious summary ⟦OWNER_WORDS.md:12⟧".encode("utf-8")
    summary_file.write_bytes(summary_content)

    tree_sha = hashlib.sha256(engine_content).hexdigest()

    class CheckerWorkspace:
        def __init__(self):
            self.root = ws_dir
            self.current_id = EXPECTED_CHECKER_ID
            self.tree = engine_file
            self.tree_sha = tree_sha
            self.raw_paths = [raw_file]
            self.summary_paths = [summary_file]
            self.marker_path = ws_dir / "checker.freeze.json"

    return CheckerWorkspace()


def test_freeze_writes_marker_and_locks_raws(workspace):
    marker = freeze_checker(workspace)

    marker_path = workspace.marker_path
    assert marker_path.exists(), "Freeze marker file must exist"

    with open(marker_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    assert data.get("checker_id") == EXPECTED_CHECKER_ID
    assert data.get("tree_sha") == workspace.tree_sha

    for path in workspace.raw_paths + workspace.summary_paths:
        with pytest.raises((PermissionError, OSError, IOError, RuntimeError)):
            with open(path, "w", encoding="utf-8") as f:
                f.write("attempt write")


def test_recalc_c13_c14_single_version(workspace):
    freeze_marker = freeze_checker(workspace)

    raw_hash_before = hashlib.sha256(workspace.raw_paths[0].read_bytes()).hexdigest()
    summary_hash_before = hashlib.sha256(workspace.summary_paths[0].read_bytes()).hexdigest()

    res_c13 = recalc_corpus("c13", freeze_marker)
    res_c14 = recalc_corpus("c14", freeze_marker)

    assert res_c13.get("checker_id") == EXPECTED_CHECKER_ID
    assert res_c14.get("checker_id") == EXPECTED_CHECKER_ID

    assert res_c13.get("path") != str(workspace.raw_paths[0])
    assert res_c13.get("path") != str(workspace.summary_paths[0])
    assert res_c14.get("path") != str(workspace.raw_paths[0])
    assert res_c14.get("path") != str(workspace.summary_paths[0])

    raw_hash_after = hashlib.sha256(workspace.raw_paths[0].read_bytes()).hexdigest()
    summary_hash_after = hashlib.sha256(workspace.summary_paths[0].read_bytes()).hexdigest()

    assert raw_hash_before == raw_hash_after
    assert summary_hash_before == summary_hash_after
