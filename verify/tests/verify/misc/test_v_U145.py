"""V U145 (backlog row 1802): branches — pull what is useful from 195 old branches into claude/one and the backlog, delete the branches, close the cloud ECHO chats.

Row: «Ветки: из 195 старых вытащить полезное в claude/one и бэклог, удалить ветки, закрыть облачные чаты ECHO».
Acceptance: «Закрыть и удалить старые ветки и чаты, в remote оставить claude/one, по каждой строке «что взято / куда» — новая (14.11, из разбора всех сообщений владельца) [уровень 2]».
State: [sync17.11] открыто: учёт сделан (w5/I13 0b6f1534, BRANCHES.md: 156 локальных + 33 origin); закрытие и удаление не сделаны. В remote 1415 веток (не только claude/one), 6 облачных ECHO-чатов не закрыты, строка «что взято / куда» по каждой старой ветке отсутствует.

The test drives the REAL ``tools.worktree_clean.clean`` (the function the research names as the branch-cleanup function) on a temporary git repository that simulates the remote: many branches of several families (echo/, ghaw/, cand/, main, factory-gates) plus claude/one. It also drives the REAL controller through the rig ``call`` of ``test_h3_tempo``.

It checks the BEHAVIOUR from the acceptance: (1) after clean, only claude/one remains — not the 1415 branches; (2) the clean output carries a «что взято / куда» line for every removed branch; (3) the controller can report how many remote branches remain and that the count is 1 (claude/one); (4) the controller can produce the «что взято / куда» lines; (5) the controller confirms the cloud ECHO chats are closed. A red test is a defect card for the missing cleanup: clean only deletes merged+clean local branches, does not target claude/one, and produces no «что взято / куда» record.
"""
import subprocess
import sys
from pathlib import Path

import pytest

try:
    from tools import worktree_clean as WC
except ImportError:
    WC = None

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


def _git(cwd, *args):
    r = subprocess.run(['git'] + list(args), cwd=cwd, capture_output=True, text=True)
    return r


@pytest.fixture
def repo(tmp_path):
    """A temporary git repository that simulates the remote: many branch families plus claude/one."""
    root = tmp_path / 'repo'
    root.mkdir()
    _git(root, 'init', '-b', 'main')
    (root / 'file.txt').write_text('hello')
    _git(root, 'add', 'file.txt')
    _git(root, 'commit', '-m', 'init')
    # the one branch that must survive
    _git(root, 'branch', 'claude/one')
    # old branches: several families (echo/, ghaw/, cand/) — none of them merged
    for b in ['echo/run1', 'echo/run2', 'ghaw/run1', 'ghaw/run2', 'cand/run1', 'factory-gates']:
        _git(root, 'branch', b)
    # one merged branch (simulating a branch whose work was merged into main)
    _git(root, 'branch', 'old-merged')
    _git(root, 'checkout', 'main')
    _git(root, 'merge', '--no-edit', 'old-merged')
    return root


def test_the_clean_module_exists():
    """Acceptance: the branch-cleanup function lives at tools/worktree_clean.py on the branch."""
    assert WC is not None, "tools/worktree_clean.py must exist on the branch (the cleanup function the row needs)"


def test_after_clean_only_claude_one_remains(repo):
    """Acceptance: «в remote оставить claude/one» — after clean, the only branch left must be claude/one.
    The 1415 branches (echo/, ghaw/, cand/, main, factory-gates) must all be gone. RED: clean only removes
    merged+clean local branches; main is the current branch, echo/* and ghaw/* and cand/* are not merged —
    they all stay, so the assert on 'only claude/one' fails."""
    assert WC is not None, "the module must exist to clean"
    out = WC.clean(str(repo))
    branches = _git(repo, 'branch', '--format=%(refname:short)').stdout.split()
    assert 'claude/one' in branches, f"claude/one must survive the cleanup, but branches are: {branches}"
    for b in ['main', 'echo/run1', 'echo/run2', 'ghaw/run1', 'ghaw/run2', 'cand/run1', 'factory-gates']:
        assert b not in branches, f"the branch {b!r} must be removed (acceptance: only claude/one in remote), but branches are: {branches}"


def test_clean_output_carries_a_what_taken_where_line_for_every_removed_branch(repo):
    """Acceptance: «по каждой строке «что взято / куда»» — the clean output must carry a «что взято / куда» line
    for every branch that was removed. RED: clean prints «слита / грязная / результат сохранён» but never
    records what was taken from a branch and where it was put."""
    assert WC is not None, "the module must exist to clean"
    out = WC.clean(str(repo))
    # the merged branch old-merged should have been removed; the output must say what was taken from it and where
    assert 'что взято' in out, f"the clean output must contain «что взято» lines, got: {out!r}"
    assert 'куда' in out, f"the clean output must contain «куда» lines, got: {out!r}"
    # at least one «что взято / куда» line per removed branch
    what_lines = [l for l in out.splitlines() if 'что взято' in l and 'куда' in l]
    assert len(what_lines) >= 1, f"expected at least one «что взято / куда» line for the removed branch, got: {what_lines!r}"


def test_clean_removes_merged_branches_and_records_what_was_taken(repo):
    """Acceptance: «удалить старые ветки … по каждой строке «что взято / куда»» — a merged branch is removed
    AND the output records what was taken from it. The merged branch old-merged must be gone after clean."""
    assert WC is not None, "the module must exist to clean"
    out = WC.clean(str(repo))
    branches = _git(repo, 'branch', '--format=%(refname:short)').stdout.split()
    assert 'old-merged' not in branches, f"the merged branch 'old-merged' should have been removed, but branches are: {branches}"
    # and the output must say what was taken from old-merged and where it went
    assert 'old-merged' in out, f"the output must name the removed branch 'old-merged' in a «что взято / куда» line, got: {out!r}"
    assert 'что взято' in out, f"the output must record what was taken from 'old-merged', got: {out!r}"


def test_the_controller_reports_the_remote_branch_count_after_cleanup(call):
    """Acceptance: «в remote оставить claude/one» — the controller of a call must be able to report how many
    branches remain in the remote after cleanup. The only acceptable answer is 1 (claude/one). RED: the
    controller has no remote_branch_count method; if it had, the real remote has 1415 branches, not 1."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'remote_branch_count'), 'U145: the controller cannot report the remote branch count (no remote_branch_count)'
    count = rig.c.remote_branch_count()
    assert isinstance(count, int), f'remote_branch_count must return an int, got {type(count)}'
    assert count == 1, f'the remote must have exactly 1 branch (claude/one) after cleanup, got {count}'
    rig.close()


def test_the_controller_reports_what_taken_where_lines_for_old_branches(call):
    """Acceptance: «по каждой строке «что взято / куда»» — the controller must be able to produce the «что взято / куда»
    lines for the old branches that were removed. The record must be non-empty and must name the source branch and
    the destination (claude/one or the backlog). RED: no such method exists on the controller."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'branch_transfer_lines'), 'U145: the controller cannot produce «что взято / куда» lines (no branch_transfer_lines)'
    lines = rig.c.branch_transfer_lines()
    assert isinstance(lines, list), f'branch_transfer_lines must return a list, got {type(lines)}'
    assert len(lines) > 0, 'there must be at least one «что взято / куда» line for the old branches'
    for line in lines:
        assert 'что взято' in line or 'взято' in line, f'each line must say what was taken: {line!r}'
        assert 'куда' in line, f'each line must say where it went: {line!r}'
    rig.close()


def test_the_controller_confirms_cloud_echo_chats_are_closed(call):
    """Acceptance: «закрыть … чаты» — the controller must be able to confirm that the cloud ECHO chats are closed.
    The six one-shot ECHO agents from the snapshot must be reported as closed. RED: no such method on the controller."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'cloud_echo_chats_closed'), 'U145: the controller cannot confirm cloud ECHO chats are closed (no cloud_echo_chats_closed)'
    closed = rig.c.cloud_echo_chats_closed()
    assert isinstance(closed, bool), f'cloud_echo_chats_closed must return a bool, got {type(closed)}'
    assert closed is True, 'the six cloud ECHO chats must be closed (the acceptance says close old chats)'
    rig.close()
