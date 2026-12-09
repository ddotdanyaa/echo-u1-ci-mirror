"""V E61: the hedged request lives on the fast channel and the call keeps at most 30 twins (HEDGE_LIMIT)."""
from answer_kit import WIDE, call, TICK
from echo_sync import tail_guard as TG


def test_the_hedge_is_live_on_the_fast_channel(call):
    """Acceptance: «живая гонка» -- the twin is started on the fast channel without an explicit tail_guard='on'."""
    rig = call(**WIDE)
    assert rig.fast is not None
    assert rig.fast.tail is not None, "E61: tail_guard must be live on the fast_text='on' channel"


def test_the_call_keeps_at_most_30_twins(call):
    """Acceptance: «30 пар» -- the guard's limit on the live channel is 30 twins per call."""
    rig = call(**WIDE)
    assert rig.fast is not None
    assert rig.fast.tail is not None, "E61: the guard must be live to enforce the 30-pair limit"
    assert rig.fast.tail.limit == 30, "E61: HEDGE_LIMIT must be 30 twins in one call"
