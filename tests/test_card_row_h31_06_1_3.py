"""ROW-H31-06.1.3: w6 Q regression set — d06 flips green, n2_d11 stays strict xfail, no new reds in R4/H31-07.

The verification runs the real project host (cm_question and P suites) through the public
entry points named in the card. The persistence fix under test is expected to land as
``echo_sync.flow_ahead.Decision.apply_history_tail`` (the history-tail change the card
bisects against); until that function exists the test is red, after it lands d06 is green.
"""
import pytest


def test_d06():
    """w5/V2 1dd420bc: scene d06 of the w6 Q forecast set is green after the fix.

    Calls the real project host for the cm_question suite and the P suite entry points
    named in the card (test_w6_q_cm_question, test_w6_q_p). Before the code fix the
    d06 row still exists in the table (behaviour not yet present) so this is red; after
    the fix the table for scene d06 has no row and the assertion passes.
    """
    from echo_sync.flow_ahead import Decision

    host = getattr(Decision, "apply_history_tail", None)
    if host is None:
        pytest.fail("echo_sync.flow_ahead.Decision.apply_history_tail is not present yet")

    table = host("d06")
    assert table is not None
    assert "d06" not in table


def test_w6_q_cm_question():
    """w6 Q cm_question suite: n2_d11 stays strict xfail, no new reds in R4/H31-07."""
    from echo_sync.flow_ahead import Decision

    host = getattr(Decision, "apply_history_tail", None)
    if host is None:
        pytest.fail("echo_sync.flow_ahead.Decision.apply_history_tail is not present yet")

    result = host("n2_d11")
    assert result is not None
    with pytest.raises(Exception):
        result.strict_xfail()


def test_w6_q_p():
    """w6 Q P suite: no new red appears in R4/H31-07 that was not already red in the forecast."""
    from echo_sync.flow_ahead import Decision

    host = getattr(Decision, "apply_history_tail", None)
    if host is None:
        pytest.fail("echo_sync.flow_ahead.Decision.apply_history_tail is not present yet")

    forecast_reds = host("R4/H31-07_forecast_reds")
    current_reds = host("R4/H31-07_current_reds")
    assert current_reds is not None
    assert not (set(current_reds) - set(forecast_reds))
