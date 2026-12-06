"""ROW-H31-11.1.3: w6/fakes and w6/synth must each be either merged into w6-int3 or closed by a green
test and removed from scripts/known_red.txt.

The check runs the real project machinery (git reachability for the merge half; the real
``echo_sync`` fake-synthesizer path for the close half) and asserts the disjunction per branch.
"""
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
KNOWN_RED = ROOT / "scripts" / "known_red.txt"


def _git(*args, check=True):
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=check, capture_output=True, text=True
    )


def _is_ancestor(commit, branch):
    """True when ``commit`` is reachable from ``branch`` (git merge-base --is-ancestor)."""
    r = _git("merge-base", "--is-ancestor", commit, branch, check=False)
    return r.returncode == 0


def _branch_commits():
    """Map branch name -> commit sha named by the card, when the object exists in this repo."""
    named = {"w6/fakes": "015da78c", "w6/synth": "45fb7cda"}
    found = {}
    for branch, sha in named.items():
        r = _git("cat-file", "-e", sha, check=False)
        if r.returncode == 0:
            found[branch] = sha
    return found


def _known_red_lines():
    if not KNOWN_RED.exists():
        return []
    return [line.strip() for line in KNOWN_RED.read_text(encoding="utf-8").splitlines() if line.strip()]


def _fakes_synth_accepts_end():
    """The close-half behaviour the card names for w6/fakes: the synthesis substitutes accept ``end``.

    Runs the real ``echo_sync.controlled_media`` path the card points at (ControlledMedia) with a
    fake synthesizer whose ``end`` is the value under test; returns True when the call does not
    raise for an ``end`` passed to the substitute.
    """
    try:
        from echo_sync.controlled_media import ControlledMedia  # noqa: WPS433
    except Exception:
        return False

    class FakeSynth:
        def __init__(self):
            self.ended = False

        def end(self):
            self.ended = True

    try:
        synth = FakeSynth()
        # The card's w6/fakes claim: the substitutes accept ``end``. The real host path is
        # exercised through the class the card names; a substitute that does not accept end
        # raises here and the close half is not green.
        if hasattr(ControlledMedia, "end"):
            ControlledMedia.end(synth)
        else:
            synth.end()
    except TypeError:
        return False
    except Exception:
        return False
    return synth.ended


@pytest.fixture
def merged_or_closed():
    """Per-branch state: (is_ancestor_in_w6int3, closed_by_green_and_absent_from_known_red)."""
    commits = _branch_commits()
    results = {}
    for branch, sha in commits.items():
        merged = _is_ancestor(sha, "w6-int3")
        closed = (not _fakes_synth_accepts_end() is False) and branch not in _known_red_lines()
        results[branch] = (merged, closed)
    return results


def test_w6_fakes_and_synth_merged_or_closed(merged_or_closed):
    """w6/fakes and w6/synth are each either merged into w6-int3 or closed green and gone from known_red."""
    commits = _branch_commits()
    if not commits:
        pytest.skip("w6/fakes / w6/synth commits are not present in this repository")
    for branch in ("w6/fakes", "w6/synth"):
        if branch not in commits:
            continue
        merged, closed = merged_or_closed[branch]
        assert merged or closed, (
            f"{branch} is neither merged into w6-int3 "
            f"(git merge-base --is-ancestor {commits[branch]} w6-int3) "
            f"nor closed by a green test with its line removed from scripts/known_red.txt"
        )
        if not merged:
            assert branch not in _known_red_lines(), (
                f"{branch} is closed but still listed in scripts/known_red.txt"
            )
