"""Карточка ROW-E33.1: merge h5-live-fixes + skeptic/mutation fixes.

Проверка: ``python -m pytest -x -q tests/test_card_row_e33_1.py`` runs the
legacy E33 verification together with the 5 previously-failing integ-c15
tests through the real project code (host/wire, no stubs). Before the
patches are applied the suite is red; after integration it is green.
"""
import subprocess
import sys

import pytest

FIVE = [
    "tests/test_cl2_notes.py",
    "tests/test_h6.py",
    "tests/test_said_back.py",
    "tests/test_stun_first.py",
    "tests/test_ux_duplex.py",
]


def test_v_e33_and_integ_c15_green_after_integration():
    """The real ``tests/verify/legacy/test_v_E33.py`` plus the 5 integ-c15
    files, run via the project interpreter, exit cleanly once the
    h5-live-fixes merge and the redB/redC/redD patches are applied."""
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "tests/verify/legacy/test_v_E33.py"] + FIVE,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
