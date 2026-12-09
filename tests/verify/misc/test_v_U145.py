"""V U145 (backlog row 1802): branches — pull what is useful from 195 old branches into claude/one and the backlog, delete the branches, close the cloud ECHO chats.

Row: «Ветки: из 195 старых вытащить полезное в claude/one и бэклог, удалить ветки, закрыть облачные чаты ECHO».
Acceptance: «Закрыть и удалить старые ветки и чаты, в remote оставить claude/one, по каждой строке «что взято / куда» — новая (14.11, из разбора всех сообщений владельца) [уровень 2]».
State: в remote 1415 веток (не только claude/one); закрытие и удаление не сделаны; строка «что взято / куда» по каждой старой ветке отсутствует.

The test drives the REAL ``tools.worktree_clean.clean`` (the branch-cleanup function the research names) on a temporary
git repository that simulates the remote: many branch families (echo/, ghaw/, cand/, main, factory-gates) each with its
own commit, plus claude/one with its own commit. It checks the BEHAVIOUR the acceptance names: after clean only
claude/one must remain, and the clean output must carry a «что взято / куда» line for every removed branch naming the
source branch and the destination (claude/one or the backlog).

Red now: ``clean`` only deletes branches that are merged into main AND clean; in this repo none of the old families is
merged, so nothing is removed and no «что взято / куда» line is emitted. The test fails on the behaviour assert, not on
a missing name.
"""
import subprocess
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
def remote_repo(tmp_path):
    """A temporary git repository that simulates the remote: claude/one plus many old branch families, each with its own commit."""
    root = tmp_path / 'repo'
    root.mkdir()
    _git(root, 'init', '-b', 'main')
    (root / 'file.txt').write_text('hello')
    _git(root, 'add', 'file.txt')
    _git(root, 'commit', '-m', 'init')
    # claude/one with its own commit (the one branch that must survive)
    _git(root, 'checkout', '-b', 'claude/one')
    (root / 'file.txt').write_text('claude-one')
    _git(root, 'add', 'file.txt')
    _git(root, 'commit', '-m', 'claude/one commit')
    # old branch families: each gets its own commit so they are NOT merged into main
    _git(root, 'checkout', 'main')
    for b in ['echo/run1', 'echo/run2', 'ghaw/run1', 'ghaw/run2', 'cand/run1', 'factory-gates']:
        _git(root, 'checkout', '-b', b)
        (root / f'{b.replace("/", "_")}.txt').write_text(b)
        _git(root, 'add', f'{b.replace("/", "_")}.txt')
        _git(root, 'commit', '-m', f'{b} commit')
    # back on main (the branch the owner works from)
    _git(root, 'checkout', 'main')
    return root


def test_the_clean_module_exists():
    """The branch-cleanup function lives at tools/worktree_clean.py on the branch (the function the row needs)."""
    assert WC is not None, "tools/worktree_clean.py must exist on the branch (the cleanup function the row needs)"


def test_after_clean_only_claude_one_remains(remote_repo):
    """Acceptance: «в remote оставить claude/one» — after clean, the only branch left must be claude/one.
    The old families (echo/, ghaw/, cand/, main, factory-gates) must all be gone. RED: clean only removes
    merged+clean branches; none of the families is merged, so they all stay and the assert fails."""
    assert WC is not None, "the module must exist to clean"
    out = WC.clean(str(remote_repo))
    branches = _git(remote_repo, 'branch', '--format=%(refname:short)').stdout.split()
    assert 'claude/one' in branches, f"claude/one must survive the cleanup, but branches are: {branches}"
    for b in ['main', 'echo/run1', 'echo/run2', 'ghaw/run1', 'ghaw/run2', 'cand/run1', 'factory-gates']:
        assert b not in branches, f"the branch {b!r} must be removed (acceptance: only claude/one in remote), but branches are: {branches}"


def test_clean_output_carries_what_taken_where_for_every_removed_branch(remote_repo):
    """Acceptance: «по каждой строке «что взято / куда»» — the clean output must carry a «что взято / куда» line
    for every branch that was removed, naming the source branch and the destination (claude/one or the backlog).
    RED: clean prints «слита / грязная / результат сохранён» but never records what was taken and where it was put."""
    assert WC is not None, "the module must exist to clean"
    out = WC.clean(str(remote_repo))
    removed = {'main', 'echo/run1', 'echo/run2', 'ghaw/run1', 'ghaw/run2', 'cand/run1', 'factory-gates'}
    # the output must contain at least one «что взято / куда» line per removed branch
    what_lines = [l for l in out.splitlines() if 'что взято' in l and 'куда' in l]
    assert len(what_lines) >= len(removed), (
        f"expected at least {len(removed)} «что взято / куда» lines (one per removed branch), got {len(what_lines)}: {what_lines!r}"
    )
    # every removed branch must be named in some «что взято / куда» line
    named = set()
    for line in what_lines:
        for b in removed:
            if b in line:
                named.add(b)
    missing = removed - named
    assert not missing, f"the «что взято / куда» lines must name every removed branch; missing: {missing}"
    # every line must say where the content went (claude/one or backlog)
    for line in what_lines:
        assert 'claude/one' in line or 'бэклог' in line or 'backlog' in line, (
            f"each «что взято / куда» line must name the destination (claude/one or backlog), got: {line!r}"
        )


def test_clean_does_not_delete_claude_one_even_when_not_merged(remote_repo):
    """Acceptance: «в remote оставить claude/one» — claude/one must survive even though it is not merged into main.
    RED: the current clean deletes any merged+clean branch that is not the current branch; if claude/one were
    considered merged (same commit as another branch) it would be deleted. The function must explicitly protect it."""
    assert WC is not None, "the module must exist to clean"
    out = WC.clean(str(remote_repo))
    branches = _git(remote_repo, 'branch', '--format=%(refname:short)').stdout.split()
    assert 'claude/one' in branches, f"claude/one must survive the cleanup, but branches are: {branches}"
