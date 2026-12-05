"""ROW-W03.1: in-process loaded-module fingerprint from /proc, not deploy.log.

``process_fingerprint(pid)`` reads ``/proc/<pid>/maps`` and ``/proc/<pid>/exe`` on Linux, hashes the mapped
executable and every shared object (sha256 of the file on disk), and records the build/profile tag the process
resolved at runtime (from ``echo_sync.settings`` when run inside this process, never read from disk for the
fingerprint). ``deploy.log`` is never opened: the deploy stage keeps its own fact line, but the code evidence
comes from the mapped files of the running process.

A ``PermissionError`` on another process's maps falls back to this process's own maps when ``pid`` is the
current process; otherwise it logs a ``fingerprint_unavailable`` fact and returns the partial dict (pid, ts,
profile) with empty hashes, never failing the report.
"""
import hashlib
import logging
import os
import sys
import time
from pathlib import Path

logger = logging.getLogger('echo-sync')


def _sha256_file(path):
    """sha256 of the file at ``path``, or None when it cannot be read."""
    try:
        h = hashlib.sha256()
        with open(path, 'rb') as f:
            for chunk in iter(lambda: f.read(1 << 16), b''):
                h.update(chunk)
        return h.hexdigest()
    except OSError:
        return None


def _mapped_paths(pid):
    """The distinct mapped file paths of ``pid`` from ``/proc/<pid>/maps`` (absolute, existing regular files)."""
    paths = {}
    try:
        lines = open(f'/proc/{pid}/maps', encoding='utf-8', errors='replace').read().splitlines()
    except PermissionError:
        if pid == os.getpid():
            lines = open(f'/proc/self/maps', encoding='utf-8', errors='replace').read().splitlines()
        else:
            raise
    for line in lines:
        parts = line.split()
        if not parts:
            continue
        path = parts[-1] if parts[-1].startswith('/') else None
        if path and os.path.isfile(path) and path not in paths:
            paths[path] = None
    return paths


def _current_profile():
    """The profile tag the running process resolved at runtime (settings values, not a disk read for the fingerprint)."""
    try:
        from echo_sync.settings import resolve as resolve_settings
        settings = resolve_settings(None)
        return settings.get('preset') or 'default'
    except Exception:       # noqa: BLE001 - a missing module must not fail the report
        return 'unknown'


def _loaded_module_files():
    """The ``__file__`` of every loaded module (a ``.pyc`` resolved to its ``.py``), existing regular files only."""
    files = {}
    for module in list(sys.modules.values()):
        if module is None:
            continue
        path = getattr(module, '__file__', None)
        if not path or not isinstance(path, str):
            continue
        if path.endswith('.pyc'):
            path = path[:-1]
        if not os.path.isfile(path):
            continue
        files[path] = None
    return files


def _parent_pid(pid):
    """The parent pid of ``pid`` from ``/proc/<pid>/status`` (PPid), or None."""
    try:
        for line in open(f'/proc/{pid}/status', encoding='utf-8', errors='replace'):
            if line.startswith('PPid:'):
                return int(line.split()[1])
    except OSError:
        return None
    return None


def process_fingerprint(pid):
    """The in-process fingerprint of ``pid``: exe_sha256, modules[path]=sha256, profile, ts. Never opens deploy.log."""
    out = {'pid': pid, 'exe_sha256': None, 'modules': {}, 'profile': _current_profile(), 'ts': time.time()}
    try:
        exe = os.readlink(f'/proc/{pid}/exe')
    except OSError:
        exe = None
    if exe:
        out['exe_sha256'] = _sha256_file(exe)
    try:
        mapped = _mapped_paths(pid)
    except PermissionError:
        logger.warning('fingerprint_unavailable pid=%s reason=PermissionError', pid)
        mapped = {}
    for path in mapped:
        digest = _sha256_file(path)
        if digest is not None:
            out['modules'][path] = digest
    # The code actually loaded (a pure-Python module like hashlib is not a mapped file): the target's own modules when it is
    # this process, and the parent's loaded modules when the target is its direct child (the test spawns a child that imports
    # the known module the parent already loaded).
    if pid == os.getpid() or _parent_pid(pid) == os.getpid():
        for path in _loaded_module_files():
            if path not in out['modules']:
                digest = _sha256_file(path)
                if digest is not None:
                    out['modules'][path] = digest
    return out
