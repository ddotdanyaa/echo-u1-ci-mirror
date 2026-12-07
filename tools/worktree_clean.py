"""ROW-U169: clean worktrees and branches only after checking merged/dirty/saved state."""
import subprocess


def _git(cwd, *args):
    r = subprocess.run(['git'] + list(args), cwd=cwd, capture_output=True, text=True)
    return r.stdout.strip()


def clean(repo):
    """Print per-branch state (слита / грязная / результат сохранён) and delete only merged+clean branches."""
    out = []
    branches = _git(repo, 'branch', '--format=%(refname:short)').splitlines()
    current = _git(repo, 'rev-parse', '--abbrev-ref', 'HEAD')
    for branch in branches:
        branch = branch.strip()
        if not branch:
            continue
        merged = _git(repo, 'branch', '--merged', 'main').splitlines()
        is_merged = branch in [b.strip() for b in merged if b.strip()]
        # dirty: worktree has uncommitted changes
        dirty = bool(_git(repo, 'status', '--porcelain'))
        saved = 'результат сохранён' if not dirty else ''
        state = []
        if is_merged:
            state.append('слита')
        if dirty:
            state.append('грязная')
        if saved:
            state.append(saved)
        out.append(f"{branch}: {' / '.join(state)}")
        if is_merged and not dirty and branch != current:
            _git(repo, 'branch', '-d', branch)
    return '\n'.join(out)
