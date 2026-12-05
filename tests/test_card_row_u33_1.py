import os

import pytest

from tools.replay.run_record import ComparableRunRecord, make_record, read_run_record


def test_record_roundtrip_persists_all_seven_fields(tmp_path):
    output_dir = str(tmp_path)
    record = make_record(
        version="1.0.0",
        profile="default",
        flags=["flag_a", "flag_b"],
        input_hash="abc123",
        verifier_hash="def456",
        output_dir=output_dir,
        completed=True,
    )
    record.write()
    path = os.path.join(output_dir, ".run_record.json")
    assert os.path.isfile(path)
    loaded = read_run_record(output_dir)
    assert loaded.version == "1.0.0"
    assert loaded.profile == "default"
    assert set(loaded.flags) == {"flag_a", "flag_b"}
    assert loaded.input_hash == "abc123"
    assert loaded.verifier_hash == "def456"
    assert loaded.output_dir == output_dir
    assert loaded.completed is True


def test_missing_record_file_is_not_completed(tmp_path):
    loaded = read_run_record(str(tmp_path))
    assert loaded.completed is False
