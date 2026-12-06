"""ROW-E26.3.1: echo_sync/ gains files mentioning 'manual' and 'dysarthr'.

The test is red before the code change (count_grep returns 0) and green after
the files appear in echo_sync/.
"""
import os
from pathlib import Path

import pytest


def count_grep(root, needle):
    """Count files under ``root`` whose text contains ``needle`` (helper from the existing guard)."""
    hits = 0
    for dirpath, _dirnames, filenames in os.walk(root):
        for name in filenames:
            path = os.path.join(dirpath, name)
            try:
                with open(path, "r", encoding="utf-8", errors="ignore") as fh:
                    if needle in fh.read():
                        hits += 1
            except OSError:
                continue
    return hits


def test_E26_manual_mode_settings_present():
    assert count_grep("echo_sync", "manual") > 0
    assert count_grep("echo_sync", "dysarthr") > 0
