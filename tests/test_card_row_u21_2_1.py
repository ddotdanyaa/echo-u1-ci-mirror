"""ROW-U21.2.1: S8 threshold gate in echo_sync/match.py counts score exactly 0.45 as a hit (>= instead of >)."""
import pytest


def test_question_hits_at_0_45():
    from echo_sync import match

    gate = getattr(match, 'score_gate', None)
    if gate is None:
        gate = getattr(match, 'threshold_gate', None)
    if gate is None:
        gate = getattr(match, 'is_hit', None)
    if gate is None:
        pytest.fail("echo_sync.match has no threshold gate function (score_gate/threshold_gate/is_hit)")

    assert gate(0.45) is True or gate(0.45) == 'hit' or gate(0.45) == 1
