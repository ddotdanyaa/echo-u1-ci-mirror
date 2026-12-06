"""Карточка ROW-U33.1: comparable-run identity and completion fact schema.

The tests exercise the real project code in tools.replay.contract
(the record model, its atomic persistence and the ``make_record`` factory),
not hand-made stubs.
"""
from tools.replay.contract import (
    ComparableRunRecord,
    load_record,
    make_record,
    save_record,
)


def test_record_roundtrip_persists_all_seven_fields(tmp_path):
    record = make_record(
        version="1.0.0",
        profile="nightly-replay",
        flags=["a", "b", "c"],
        input_hash="sha256:input",
        verifier_hash="sha256:verifier",
        output_dir=str(tmp_path),
        completed=True,
    )
    save_record(record, str(tmp_path))
    loaded = load_record(str(tmp_path))
    assert isinstance(loaded, ComparableRunRecord)
    assert loaded.version == "1.0.0"
    assert loaded.profile == "nightly-replay"
    assert loaded.flags == frozenset(["a", "b", "c"])
    assert loaded.input_hash == "sha256:input"
    assert loaded.verifier_hash == "sha256:verifier"
    assert loaded.output_dir == str(tmp_path)
    assert loaded.completed is True


def test_missing_record_file_is_not_completed(tmp_path):
    missing = str(tmp_path / "does-not-exist")
    loaded = load_record(missing)
    assert loaded.completed is False
