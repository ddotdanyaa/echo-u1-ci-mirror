"""ROW-U33.2: replay results are isolated per comparable run identity.

Two replays that differ only by ``input_hash`` must get separate output
directories (derived from the run identity) and must never write into a
shared/global path. A persisted record is marked ``completed=True`` only
when the replay finishes; a failing/interrupted replay leaves
``completed=False``.

The behaviour is exercised through the real project code: the identity
function and the replay writer live in ``tools.replay.stand`` (the module
the card names as the closest one in the repository map). The test names
the new function ``replay_output_dir`` and the new ``completed`` field the
card describes; the code edit that follows will create them, which is why
this test is red before that edit and green after it.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

import pytest


def _stand():
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "replay"))
    import stand  # noqa: F401  (imported for side effect / module identity)

    sys.path.pop(0)
    return sys.modules["stand"]


def _artifacts_root(tmp_path):
    root = tmp_path / "replay_root"
    root.mkdir()
    return root


def _write_record(path, record):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(record, fh, ensure_ascii=False)


def _read_record(path):
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def test_different_input_hash_gets_separate_output_dir(tmp_path):
    """Two replays differing only by input_hash get separate output dirs; files do not collide."""
    stand = _stand()
    root = _artifacts_root(tmp_path)

    base = dict(version="v1", profile="p", flags="f", verifier_hash="vh")
    a = dict(base, input_hash="ih-a")
    b = dict(base, input_hash="ih-b")

    dir_a = stand.replay_output_dir(root, **a)
    dir_b = stand.replay_output_dir(root, **b)

    assert dir_a != dir_b
    assert str(dir_a).startswith(str(root))
    assert str(dir_b).startswith(str(root))

    # The writer must place its file inside the identity-derived directory.
    rec_a = {"completed": False}
    rec_b = {"completed": False}
    stand.write_replay_result(dir_a, "result.json", rec_a)
    stand.write_replay_result(dir_b, "result.json", rec_b)

    assert (Path(dir_a) / "result.json").exists()
    assert (Path(dir_b) / "result.json").exists()
    # Same filename in both dirs must not collide: both files exist, distinct content.
    assert _read_record(Path(dir_a) / "result.json") == rec_a
    assert _read_record(Path(dir_b) / "result.json") == rec_b


def test_completed_flag_written_only_on_success(tmp_path):
    """A successful replay writes completed=True; a failing one leaves completed=False."""
    stand = _stand()
    root = _artifacts_root(tmp_path)

    identity = dict(version="v1", profile="p", flags="f", input_hash="ih", verifier_hash="vh")
    out_dir = stand.replay_output_dir(root, **identity)

    # Successful run: the writer marks the record completed via the atomic write.
    ok_record = {"completed": False}
    stand.write_replay_result(out_dir, "ok.json", ok_record, completed=True)
    assert _read_record(Path(out_dir) / "ok.json")["completed"] is True

    # Failing run: the record is persisted with completed=False.
    fail_dir = stand.replay_output_dir(root, **dict(identity, input_hash="ih-fail"))
    fail_record = {"completed": False}
    stand.write_replay_result(fail_dir, "fail.json", fail_record, completed=False)
    assert _read_record(Path(fail_dir) / "fail.json")["completed"] is False
