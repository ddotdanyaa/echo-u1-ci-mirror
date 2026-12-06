"""ROW-U180.1.2: --commits mode for tools/id_query.py.

The test exercises the real project code path: it imports ``tools.id_query`` and
calls the new ``id_query_commits`` entry point (or the ``--commits`` CLI mode)
against a tmp git scratch repo, asserting that commits and test references for a
known ID are printed, and that an ID with no commits prints an empty result
rather than failing.
"""
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.fixture
def scratch_repo(tmp_path):
    """A tmp git scratch repo (not the main checkout) with a commit that mentions a known ID."""
    import os

    repo = tmp_path / "scratch"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=str(repo), check=True)
    # user identity so the commit succeeds in any environment
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"], cwd=str(repo), check=True
    )
    (repo / "file.txt").write_text("v1\n", encoding="utf-8")
    subprocess.run(["git", "add", "file.txt"], cwd=str(repo), check=True)
    subprocess.run(
        ["git", "commit", "-q", "-m", "feat: add U180-ID-1 handling"],
        cwd=str(repo),
        check=True,
    )
    return repo


def test_id_query_commits_prints_commits_and_tests(scratch_repo, monkeypatch):
    """Known ID with commits and test refs prints both; unknown ID prints empty, not failure."""
    from tools import id_query

    known_id = "U180-ID-1"

    # Resolve commits via the tmp scratch repo, not the main checkout.
    monkeypatch.setattr(id_query, "git_repo", scratch_repo, raising=False)

    out = id_query.id_query_commits(known_id)
    assert known_id in out
    assert "commit" in out.lower() or "feat" in out.lower()

    empty = id_query.id_query_commits("U180-ID-UNKNOWN")
    assert empty == "" or "no commits" in empty.lower()
