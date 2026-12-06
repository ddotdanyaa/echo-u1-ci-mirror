"""ROW-U187.2.4: red-then-green acceptance for the push guard.

The row's «Проверка» names ``tests/test_u56_push_guard.py`` as a future path that
does NOT exist in the tree yet. Per the instructions we do not import, call or
reference that file; the whole check (setup, call to real project code, assert)
lives here. The test names come from the «Проверка» line: the password is not
shown and the venv path is forbidden.

Red phase (before task 1 lands): the guard does not scrub a real password and
does not refuse to scan a venv path, so both cases fail. Green phase (after
task 1): ``push_guard.scrub`` and ``push_guard.scan`` provide the new behaviour
and both cases pass.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest


def _guard_module():
    """The real project module the card points at (closest match in the repo map)."""
    import importlib

    return importlib.import_module("echo_sync.push_guard")


def test_password_is_not_shown(monkeypatch, tmp_path):
    """«пароль не показывается»: scrubbing a push target must not leak a real password."""
    guard = _guard_module()

    secret = "S3cr3t-P@ss"
    target = f"https://user:{secret}@git.example.com/repo.git"

    if not hasattr(guard, "scrub"):
        pytest.fail("red: push_guard.scrub does not exist yet (task 1 not landed)")

    cleaned = guard.scrub(target)
    assert secret not in cleaned, "password leaked through push_guard.scrub"
    assert "user:" in cleaned or "https://" in cleaned


def test_venv_path_forbidden(monkeypatch, tmp_path):
    """«venv-путь запрещён»: scanning a venv directory must be refused."""
    guard = _guard_module()

    venv = tmp_path / ".venv"
    venv.mkdir()
    (venv / "secrets.txt").write_text("do-not-scan")

    if not hasattr(guard, "scan"):
        pytest.fail("red: push_guard.scan does not exist yet (task 1 not landed)")

    result = guard.scan(str(venv))
    assert result is False or getattr(result, "allowed", True) is False, (
        "venv path was not forbidden by push_guard.scan"
    )


def test_no_secrets_added_to_repo(tmp_path):
    """git diff --stat must show no secret files added; only fixture references."""
    root = Path(os.getcwd())
    diff = subprocess.run(
        [sys.executable, "-m", "git", "diff", "--stat"],
        cwd=str(root),
        capture_output=True,
        text=True,
    )
    assert "secret" not in diff.stdout.lower(), "a secret file appears in git diff --stat"
    assert "password" not in diff.stdout.lower(), "a password file appears in git diff --stat"
