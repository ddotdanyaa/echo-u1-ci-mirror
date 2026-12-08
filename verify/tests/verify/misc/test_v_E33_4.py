"""V E33.4 (backlog row 1307): the H6–H7 skeptic files in .worktrees/h5 are not saved — tests/fixtures/run_1105_replay.json,
tests/test_h7_skeptic.py, tests/test_zz_probe.py are uncommitted; §3 of the assignment says save and check the meaning before any
cleanup; a FAILED skeptic does not mean they are useless. The merge report is also off the path: wave2/m1-report.md is not written.

Acceptance: «файлы в отдельной ветке h7-skeptic-salvage, без слияния в integ-c15; один прогон test_h7_skeptic.py на 19a6b9f, итог по
итоговой строке; красное идёт в Т; фикстура вне снимка (D-14)».

Drives the REAL host: the product's own git repository (subprocess to git) and the real filesystem (the same paths the owner would
check). A red test is a defect card for the missing branch, the missing files, the missing report and the fixture that still is not
outside the snapshot.
"""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

SKEPTIC_FILES = [
    'tests/fixtures/run_1105_replay.json',
    'tests/test_h7_skeptic.py',
    'tests/test_zz_probe.py',
]


def _git_branches():
    res = subprocess.run(['git', 'branch', '-a'], cwd=ROOT, capture_output=True, text=True)
    return res.stdout + res.stderr


def _git_ls_tree(branch, path):
    res = subprocess.run(['git', 'ls-tree', '-r', branch, '--name-only'], cwd=ROOT, capture_output=True, text=True)
    files = res.stdout.splitlines()
    return [f for f in files if f.endswith(path)]


def test_branch_h7_skeptic_salvage_exists():
    """Acceptance: «файлы в отдельной ветке h7-skeptic-salvage» — the branch must exist."""
    branches = _git_branches()
    assert 'h7-skeptic-salvage' in branches, (
        f'branch h7-skeptic-salvage does not exist in git; branches: {branches!r}'
    )


def test_skeptic_files_saved_in_the_salvage_branch():
    """Acceptance: the three skeptic files (run_1105_replay.json, test_h7_skeptic.py, test_zz_probe.py) are saved in the
    h7-skeptic-salvage branch."""
    for rel in SKEPTIC_FILES:
        found = _git_ls_tree('h7-skeptic-salvage', rel.split('/')[-1])
        assert found, (
            f'file {rel} is not saved in branch h7-skeptic-salvage: {found}'
        )


def test_skeptic_files_not_merged_into_integ_c15():
    """Acceptance: «без слияния в integ-c15» — the files must not appear in integ-c15 (the branch may not exist at all, which is
    fine; if it exists, the files must not be in it)."""
    branches = _git_branches()
    if 'integ-c15' in branches:
        for rel in SKEPTIC_FILES:
            found = _git_ls_tree('integ-c15', rel.split('/')[-1])
            assert not found, (
                f'file {rel} was merged into integ-c15 (must not be): {found}'
            )


def test_wave2_m1_report_written():
    """Acceptance: the merge report wave2/m1-report.md is written (the row: «Отчёт слияния тоже вне пути: wave2/m1-report.md не написан»)."""
    report = ROOT / 'wave2' / 'm1-report.md'
    assert report.is_file(), (
        f'wave2/m1-report.md is not written: {report} does not exist'
    )


def test_the_run_1105_replay_fixture_is_outside_the_snapshot():
    """Acceptance: «фикстура вне снимка (D-14)» — run_1105_replay.json must NOT be inside tests/fixtures/ (the snapshot). The card
    says «Фикстура run_1105_replay.json остаётся вне снимка (D-14) и не кладётся в tests/»."""
    in_snapshot = ROOT / 'tests' / 'fixtures' / 'run_1105_replay.json'
    assert not in_snapshot.exists(), (
        f'run_1105_replay.json is inside the snapshot (tests/fixtures/) — it must stay outside (D-14): {in_snapshot}'
    )


def test_commit_19a6b9f_exists_for_the_test_run():
    """Acceptance: «один прогон test_h7_skeptic.py на 19a6b9f» — the commit 19a6b9f must exist in the repository so the run can be
    checked out."""
    res = subprocess.run(['git', 'cat-file', '-t', '19a6b9f'], cwd=ROOT, capture_output=True, text=True)
    assert res.returncode == 0, (
        f'commit 19a6b9f does not exist in the repository: git cat-file -t 19a6b9f -> {res.stdout!r} {res.stderr!r}'
    )
    assert 'commit' in res.stdout, (
        f'19a6b9f is not a commit object: {res.stdout!r}'
    )
