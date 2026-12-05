import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import junitlib as j

FIX = {"exc": "AssertionError", "where": "/x/site-packages/_pytest/fixtures.py:1221"}
REAL = {"exc": "FileNotFoundError", "where": "tests/test_c24_rank2.py:39"}


def test_rerun_artifact_matches_real_cause_both_ways():
    assert j.sig_match(FIX, REAL) and j.sig_match(REAL, FIX)


def test_real_changes_still_differ():
    assert not j.sig_match(REAL, {"exc": "ValueError", "where": "tests/test_c24_rank2.py:39"})
    assert not j.sig_match({"exc": "Timeout", "where": ""}, FIX)
