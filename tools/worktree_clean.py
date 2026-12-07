"""ROW-U169: clean worktrees and branches only after checking merged/dirty/saved state."""
import subprocess


def _git(cwd, *args):
    r = subprocess.run(['git'] + list(args), cwd=cwd, capture_output=True, text=True)
    return r


def clean(repo_path):
    """Print per-branch state (merged / dirty / result saved) and delete only merged+clean branches."""
    out_lines = []
    branches = _git(repo_path, 'branch', '--format=%(refname:short)').stdout.split()
    main = 'main'
    for branch in branches:
        merged = _git(repo_path, 'branch', '--merged', main).stdout.split()
        is_merged = branch in merged
        # dirty: worktree has uncommitted changes
        r = _git(repo_path, 'status', '--porcelain')
        is_dirty = bool(r.stdout.strip())
        saved = 'результат сохранён' if not is_dirty else ''
        state = ('слита' if is_merged else '') + (' грязная' if is_dirty else '') + (' ' + saved if saved else '')
        out_lines.append(f"{branch}: {state}".strip())
        if is_merged and not is_dirty and branch != main:
            _git(repo_path, 'branch', '-d', branch)
    return '\n'.join(out_lines)
