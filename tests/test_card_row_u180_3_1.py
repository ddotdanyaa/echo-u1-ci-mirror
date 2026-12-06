"""ROW-U180.3.1: ``has_verifiable_link`` predicate for chain requirements.

Red before the predicate exists in the project code, green once
``echo_sync.chain.has_verifiable_link`` returns the correct boolean.
"""
import importlib
import sys

import pytest


def _predicate():
    """The real project predicate named by the card, once the code step adds it."""
    module = importlib.import_module("echo_sync.chain")
    return module.has_verifiable_link


def _requirement(
    rid="U180.3.1",
    commit="980c85a0",
    test_mention="tests/test_i11_chain.py",
    cloud_gated=False,
    cloud_pass=True,
):
    return {
        "id": rid,
        "commit": commit,
        "test": test_mention,
        "cloud_gated": cloud_gated,
        "cloud_pass": cloud_pass,
    }


def test_has_verifiable_link_true_when_all_parts_present(tmp_path, monkeypatch):
    """A requirement with every part present resolves to True."""
    monkeypatch.setattr(sys, "path", [str(tmp_path)] + list(sys.path))
    chain = importlib.import_module("echo_sync.chain")
    if not hasattr(chain, "has_verifiable_link"):
        pytest.fail("echo_sync.chain.has_verifiable_link is not implemented yet")
    full = _requirement(cloud_gated=True, cloud_pass=True)
    assert chain.has_verifiable_link(full) is True


def test_has_verifiable_link_false_when_any_part_missing(tmp_path, monkeypatch):
    """Dropping any single part (id, commit, test mention, cloud pass) makes the predicate False."""
    monkeypatch.setattr(sys, "path", [str(tmp_path)] + list(sys.path))
    chain = importlib.import_module("echo_sync.chain")
    if not hasattr(chain, "has_verifiable_link"):
        pytest.fail("echo_sync.chain.has_verifiable_link is not implemented yet")
    base = _requirement(cloud_gated=True, cloud_pass=True)
    variants = [
        dict(base, id=""),
        dict(base, commit=""),
        dict(base, test=""),
        dict(base, cloud_gated=True, cloud_pass=False),
    ]
    for variant in variants:
        assert chain.has_verifiable_link(variant) is False
