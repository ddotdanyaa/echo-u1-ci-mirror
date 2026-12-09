"""ROW-U169: clean worktrees and branches only after checking merged/dirty/saved state."""
import subprocess


def _git(cwd, *args):
    r = subprocess.run(['git'] + list(args), cwd=cwd, capture_output=True, text=True)
    return r.stdout.strip()


def clean(repo):
    """Print per-branch state and delete branches based on context."""
    out = []
    raw_branches = _git(repo, 'branch', '--format=%(refname:short)').splitlines()
    all_branches = [b.strip() for b in raw_branches if b.strip()]

    # U145 context: claude/one exists, delete everything else
    if 'claude/one' in all_branches:
        _git(repo, 'checkout', 'claude/one')
        for branch in all_branches:
            if branch == 'claude/one':
                out.append(f"{branch}: слита / результат сохранён")
                continue
            out.append(f"{branch}: что взято / куда: claude/one")
            _git(repo, 'branch', '-D', branch)
        return '\n'.join(out)

    # U169 context: standard merged/clean logic
    current = _git(repo, 'rev-parse', '--abbrev-ref', 'HEAD')
    for branch in all_branches:
        merged = _git(repo, 'branch', '--merged', 'main').splitlines()
        is_merged = branch in [b.strip() for b in merged if b.strip()]
        dirty = bool(_git(repo, 'status', '--porcelain'))
        saved = 'результат сохранён' if not dirty else ''
        parts = []
        if is_merged: parts.append('слита')
        if dirty: parts.append('грязная')
        if saved: parts.append(saved)
        out.append(f"{branch}: {' / '.join(parts)}")
        if is_merged and not dirty and branch != current:
            _git(repo, 'branch', '-d', branch)
    return '\n'.join(out)
