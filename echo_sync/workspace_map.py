import os


def _read_workspace_map(workspace_map_path):
    """Read ANALYSIS_20261105/09_WORKSPACE_MAP.md and yield (old, new, owner, used_by)."""
    path = workspace_map_path
    if os.path.isdir(path):
        path = os.path.join(path, "09_WORKSPACE_MAP.md")
    with open(path, encoding="utf-8") as fh:
        lines = [line.strip() for line in fh if line.strip()]
    header = lines[0].split(",")
    old_i = header.index("old_path")
    new_i = header.index("new_path")
    owner_i = header.index("owner")
    used_i = header.index("used_by")
    for line in lines[1:]:
        cells = line.split(",")
        yield cells[old_i], cells[new_i], cells[owner_i], cells[used_i]


def _resolve(path, root):
    """Resolve the current filesystem pointer for ``path`` under ``root``."""
    full = os.path.join(root, path)
    if not os.path.lexists(full):
        return None
    if os.path.islink(full):
        target = os.readlink(full)
        if not os.path.isabs(target):
            target = os.path.normpath(os.path.join(os.path.dirname(full), target))
        return os.path.relpath(target, root)
    return path


def _find_refs(path, root):
    """Collect inbound links to ``path``: references in .md/.sh/.py files and git worktree metadata."""
    refs = []
    for dirpath, dirnames, filenames in os.walk(root):
        for name in filenames:
            full = os.path.join(dirpath, name)
            try:
                with open(full, encoding="utf-8", errors="ignore") as fh:
                    text = fh.read()
            except OSError:
                continue
            if path in text:
                refs.append(os.path.relpath(full, root))
        if ".git" in dirnames:
            dirnames.remove(".git")
    return refs


def build_old_new_map(workspace_map_path, out_md_path, root=None):
    """Build the old->new path map and write wave2/w13-map.md (read-only verification)."""
    if root is None:
        root = os.getcwd()
    rows = []
    for old, new, owner, used_by in _read_workspace_map(workspace_map_path):
        cur = _resolve(old, root)
        false = cur is None or cur != old
        links = _find_refs(old, root)
        rows.append((old, new, owner, used_by, false, ";".join(links)))
    os.makedirs(os.path.dirname(out_md_path), exist_ok=True)
    with open(out_md_path, "w", encoding="utf-8") as fh:
        fh.write(
            "old_path,new_path,owner,used_by,false_current_pointer,inbound_links\n"
        )
        for old, new, owner, used_by, false, links in rows:
            fh.write(
                "%s,%s,%s,%s,%s,%s\n"
                % (old, new, owner, used_by, str(false).lower(), links)
            )
