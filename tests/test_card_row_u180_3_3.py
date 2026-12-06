"""ROW-U180.3.3: the [sync17.11] register entry records the state, the w5/I11 commit and a literal r5/I11.md link.

Red before the register write exists in the project code; green after the code
step adds ``echo_sync.sync17_register.record`` (the name the card points at) that
persists the entry the cloud-run gate reads.
"""

import json
import os
from pathlib import Path

import pytest


def _register_path(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    root.mkdir()
    register = root / "register" / "sync17.11.json"
    register.parent.mkdir(parents=True)
    monkeypatch.chdir(root)
    monkeypatch.setattr(
        "echo_sync.sync17_register.REGISTER_PATH",
        str(register),
        raising=False,
    )
    return register


def test_sync1711_state_and_commit_recorded(tmp_path, monkeypatch):
    """The register entry exists, holds the exact state string and d4d89428, and a literal r5/I11.md link."""
    register = _register_path(tmp_path, monkeypatch)

    from echo_sync import sync17_register

    state = "внесено, ждёт облачного прогона"
    sync17_register.record(state=state, commit="d4d89428", ref="w5/I11", link="r5/I11.md")

    assert register.exists(), "register/sync17.11.json was not written"
    text = register.read_text(encoding="utf-8")
    entry = json.loads(text)
    assert entry.get("state") == state
    assert entry.get("commit") == "d4d89428"
    assert entry.get("ref") == "w5/I11"
    assert "r5/I11.md" in text
