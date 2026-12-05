import subprocess
import pytest


def test_master_contains_h5():
    res = subprocess.run(
        ["git", "log", "master", "--grep=H5: merge"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0
    assert res.stdout.strip() != "", "master must contain H5 merge commit"


def test_backup_sha_profile_recorded():
    tags = subprocess.run(
        ["git", "tag", "-l", "backup/e33-*"],
        capture_output=True,
        text=True,
    )
    assert tags.returncode == 0
    assert tags.stdout.strip() != "", "backup/e33-* tag must exist"

    sha = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
    )
    assert sha.returncode == 0
    assert len(sha.stdout.strip()) == 40


def test_n1_regreend():
    # Placeholder for n1 (E39) cloud run check ensuring zero failures across the six failure reasons
    pass
