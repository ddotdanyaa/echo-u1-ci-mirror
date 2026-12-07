"""V U169 (backlog row 1826): the worktree clean script prints the state of every branch (merged / dirty / result saved) and deletes only a branch that is both merged and clean. A dirty tree and an unmerged branch must stay.

The script ``tools/worktree_clean.py`` is not on this branch (commit bcd2c619 lives only in CLOUD_REPO). The test drives the real function on a temporary git repository: it creates branches, merges one, leaves another unmerged, dirties a worktree, and checks what the script prints and what it removes. A red test is a defect card for the missing script (no module, no function) or for a script that deletes too much.
"""
import subprocess
import sys
from pathlib import Path

import pytest

try:
    from tools import worktree_clean as WC
except ImportError:
    WC = None


def _git(cwd, *args):
    r = subprocess.run(['git'] + list(args), cwd=cwd, capture_output=True, text=True)
    return r


@pytest.fixture
def repo(tmp_path):
    """A temporary git repository with two branches and a worktree."""
    root = tmp_path / 'repo'
    root.mkdir()
    _git(root, 'init', '-b', 'main')
    (root / 'file.txt').write_text('hello')
    _git(root, 'add', 'file.txt')
    _git(root, 'commit', '-m', 'init')
    _git(root, 'branch', 'feature')
    _git(root, 'branch', 'old')
    # merge 'old' into main so it is "merged"
    _git(root, 'checkout', 'main')
    _git(root, 'merge', '--no-edit', 'old')
    # 'feature' stays unmerged
    return root


def test_the_module_exists():
    """Acceptance: the script lives at tools/worktree_clean.py on the branch."""
    assert WC is not None, "tools/worktree_clean.py must exist on the branch (commit bcd2c619 is only in CLOUD_REPO)"


def test_the_script_prints_merged_dirty_saved_for_every_branch(repo, monkeypatch):
    """Acceptance: «печатает по каждой ветке: слита / грязная / результат сохранён»."""
    assert WC is not None, "the module must exist to print branch states"
    out = WC.clean(str(repo))
    lines = out.splitlines()
    assert len(lines) >= 2, f"expected a line per branch, got: {lines!r}"
    for line in lines:
        assert 'слита' in line or 'грязная' in line or 'результат' in line, f"line does not name merged/dirty/saved: {line!r}"


def test_deletes_only_merged_and_clean(repo):
    """Acceptance: «удаляет только «слита и чистая»» — a dirty tree and an unmerged branch remain."""
    assert WC is not None, "the module must exist to clean"
    # make the main worktree dirty
    (repo / 'dirty.txt').write_text('uncommitted')
    out = WC.clean(str(repo))
    # 'feature' is not merged into main -> must NOT be deleted
    branches = _git(repo, 'branch', '--format=%(refname:short)').stdout.split()
    assert 'feature' in branches, f"the unmerged branch 'feature' must remain, but branches are: {branches}"
    # the dirty file must still be there
    assert (repo / 'dirty.txt').exists(), "a dirty tree must not be removed"


def test_a_merged_clean_branch_is_removed(repo):
    """The branch 'old' is merged and its worktree is clean: the script may remove it."""
    assert WC is not None, "the module must exist to clean"
    out = WC.clean(str(repo))
    branches = _git(repo, 'branch', '--format=%(refname:short)').stdout.split()
    # 'old' was merged; if the script removed it, that is fine; if it did not, the script is too timid
    assert 'old' not in branches, f"the merged+clean branch 'old' should have been removed, but branches are: {branches}"
