"""Push guard: keep venv/site-packages paths out of findings."""

import os


_FORBIDDEN_SEGMENTS = frozenset({"venv", ".venv", "site-packages"})


def forbidden_path(path):
    """Return True when ``path`` must be excluded from findings."""
    parts = set(path.replace("\\", "/").split("/"))
    return bool(parts & _FORBIDDEN_SEGMENTS)


def scan_tree(root):
    """Walk ``root`` and return a list of file paths that are not forbidden."""
    findings = []
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            full = os.path.join(dirpath, name)
            if not forbidden_path(full):
                findings.append(full)
    return findings
