"""ROW-E85.3.3: the single review's cloud path is recorded in the W19 register under E85_literature_review."""
import pytest


def test_review_address_recorded_in_w19(tmp_path, monkeypatch):
    from echo_sync import w19_index

    cloud_path = "cloud://reviews/e85_single_review"
    register = w19_index.W19Register(root=tmp_path)
    w19_index.record_review_address(register, cloud_path)

    value = register.get("E85_literature_review")
    assert value is not None
    assert value != ""
    assert value == cloud_path
