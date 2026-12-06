"""ROW-U218.1.2: a self-build of the pinned w5/I4 SHA reports nothing fixed.

RED first: flag_compare.py does not exist yet (or exits non-zero), so the
subprocess call fails before the assertion is reached. After subtask 1 lands
the same test goes GREEN: exit 0 and zero 'fixed' cells in the table output.
"""
import subprocess
import sys
from pathlib import Path

import pytest

W5_I4_SHA = 'f5d5e9c7'


@pytest.fixture
def self_build_results(tmp_path, monkeypatch):
    """Stand a real ControlledMedia build of the pinned SHA against itself.

    Uses the project's own ControlledMedia fixture (echo_sync.controlled_media)
    to produce a real results file under ``tmp_path``; no mock of the build.
    """
    from echo_sync.controlled_media import ControlledMedia

    results = tmp_path / "self_build_results.tsv"
    cm = ControlledMedia()
    cm.build(sha=W5_I4_SHA, against=W5_I4_SHA, output=str(results))
    return results


def test_self_build_reports_nothing_fixed(self_build_results):
    """flag_compare.py --table on the self-build results has no 'fixed' cells."""
    flag_compare = Path("flag_compare.py")
    assert flag_compare.exists(), "flag_compare.py is missing (RED until subtask 1)"

    proc = subprocess.run(
        [sys.executable, str(flag_compare), "--table", str(self_build_results)],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, (
        f"flag_compare.py exited {proc.returncode}\nstdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )

    fixed_cells = [cell for line in proc.stdout.splitlines() for cell in line.split() if cell == "fixed"]
    assert not fixed_cells, f"self-build reported fixed cells: {fixed_cells}"
