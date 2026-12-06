"""ROW-U187.2.3: venv-path files must be excluded from push_guard findings.

``test_venv_path_forbidden`` creates a file under a ``venv`` / ``.venv`` /
``site-packages`` path, feeds it to ``push_guard.forbidden_path`` and runs the
scanner over the tree, then asserts the path is rejected and never appears in
the findings. Before task 1 lands this is red (venv paths are scanned); after
task 1 it is green (venv path rejected, no findings).
"""

import os
from pathlib import Path

import pytest


def make_venv_file(tmp_path, layout="venv"):
    """Create a small file under a venv-style path inside ``tmp_path``.

    ``layout`` picks one of the three variants the card names:
    ``venv``, ``.venv`` and ``site-packages``.
    """
    if layout == "site-packages":
        root = tmp_path / "venv" / "lib" / "python3.11" / "site-packages"
    elif layout == ".venv":
        root = tmp_path / ".venv" / "lib" / "python3.11" / "site-packages"
    else:
        root = tmp_path / "venv" / "lib" / "python3.11" / "site-packages"
    root.mkdir(parents=True, exist_ok=True)
    target = root / "leaked_secret.txt"
    target.write_text("sk-TEST-venv-leak-1234")
    return target


def _import_push_guard():
    import importlib

    module = importlib.import_module("echo_sync.push_guard")
    return module


def test_venv_path_forbidden(tmp_path):
    push_guard = _import_push_guard()

    for layout in ("venv", ".venv", "site-packages"):
        target = make_venv_file(tmp_path, layout=layout)

        # The venv path must be rejected by forbidden_path once task 1 lands.
        assert push_guard.forbidden_path(str(target)) is True, (
            f"venv path was not forbidden for layout {layout}: {target}"
        )

        # Running the scanner over the tree must never surface the venv file.
        findings = push_guard.scan_tree(str(tmp_path))
        assert str(target) not in findings, (
            f"venv file leaked into findings for layout {layout}: {target}"
        )
        assert target not in findings, (
            f"venv file (Path) leaked into findings for layout {layout}: {target}"
        )

        # A plain (non-venv) file in the same tree is still found, so the
        # exclusion is about venv paths and not a blanket no-findings bug.
        plain = tmp_path / "plain_secret.txt"
        plain.write_text("sk-TEST-plain-leak-5678")
        plain_findings = push_guard.scan_tree(str(tmp_path))
        assert str(plain) in plain_findings or plain in plain_findings, (
            f"plain file was unexpectedly excluded for layout {layout}: {plain}"
        )
        plain.unlink()

        target.unlink()
