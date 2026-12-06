# Перенос E50: тесты из tests/test_w9_gate.py (коммит 31d686fa старой линии factory/night-20261119, 21.11); старые тесты файла не дублируются.
"""w9-gate (N181-N184, N186): build id, xfail/skip inventory, test-wrapper exit code, heavy-slot lock, registry integrity. Real code, no mocks of the checked logic."""

import json

import re

import subprocess

import sys

import textwrap

import time

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

sys.path.insert(0, str(ROOT))

def test_e50_inventory_sees_marks_applied_through_a_name_or_the_whole_file(tmp_path):
    """The suite declares most xfails as `BROKEN = pytest.mark.xfail(...)` + `@BROKEN`, and a few as `pytestmark`: the table must count them with their reason, and a mark nobody applies is not a skip."""
    from tools.gate.inventory import inventory
    (tmp_path / 'test_alias.py').write_text(textwrap.dedent('''
        import pytest
        BROKEN = pytest.mark.xfail(strict=True, reason="registry 1.04: broken")
        LOOSE = pytest.mark.xfail(reason="registry 2.01: loose")
        NEEDS = pytest.mark.skipif(True, reason="no model")
        UNUSED = pytest.mark.skip(reason="nobody applies this")
        @BROKEN
        def test_1(): pass
        @NEEDS
        @LOOSE
        def test_2(): pass
        @BROKEN
        class TestY:
            def test_a(self): pass
            def test_b(self): pass
        def test_ok(): pass
    '''))
    (tmp_path / 'test_bare.py').write_text(textwrap.dedent('''
        from unittest import skip, expectedFailure
        @skip
        def test_s(): pass
        @expectedFailure
        def test_x(): pass
    '''))
    (tmp_path / 'test_whole.py').write_text(textwrap.dedent('''
        import pytest
        pytestmark = [pytest.mark.skip(reason="whole file waits for the phone")]
        def test_p(): pass
        class TestZ:
            def test_q(self): pass
            def test_r(self): pass
    '''))
    inv = inventory(tmp_path)
    assert (inv['skip'], inv['xfail']) == (1 + 3 + 1, 1 + 1 + 2 + 1)   # test_2 + 3 in the file + bare @skip; test_1, test_2, TestY(2) + bare @expectedFailure
    assert inv['non_strict'] == 2                                    # LOOSE and bare @expectedFailure: their XPASS passes unseen
    reasons = sorted(r['reason'] for r in inv['rows'])
    assert 'nobody applies this' not in reasons and inv['no_reason'] == 2   # the two bare marks
    assert reasons.count('registry 1.04: broken') == 2 and 'whole file waits for the phone' in reasons
    whole = [r for r in inv['rows'] if r['file'] == 'test_whole.py']
    assert [(r['kind'], r['count']) for r in whole] == [('skip', 3)]

def _gate(*args, cwd=ROOT):
    return subprocess.run([sys.executable, str(ROOT / 'tools/gate/run_gate.py'), *args], capture_output=True, text=True, cwd=cwd, timeout=120)
