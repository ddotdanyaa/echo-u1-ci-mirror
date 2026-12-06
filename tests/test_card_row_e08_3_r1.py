import pytest

from echo_sync.engine import EchoEngine


def _event_stream(tmp_path, lines):
    path = tmp_path / "e083_r1_events.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(path)


def test_E08_release_gate(tmp_path):
    """ROW-E08.3.r1: the R1-R4 gap invariants hold on the current claude/one engine.

    Replays the event stream through the real ``EchoEngine.replay_e091_gaps`` (the
    function the card's patch adds to echo_sync/engine.py) and asserts the release
    gate: cancel and confirm are seen before any reply, an interrupt during a hold
    keeps the hold without playback, a second generation replaces the first and the
    generation permission differs from the audio permission. Before the code правка
    the function is missing (or returns a partial dict) and this test is red; after
    the правка it is green.
    """
    engine = EchoEngine(path="")
    path = _event_stream(
        tmp_path,
        ["cancel", "confirm", "reply", "hold", "interrupt", "gen1", "gen2", "permit_gen", "permit_audio"],
    )
    state = engine.replay_e091_gaps(path)
    assert state["cancel_seen"] is True
    assert state["cancel_before_reply"] is True
    assert state["confirm_seen"] is True
    assert state["confirm_before_reply"] is True
    assert state["reply_seen"] is True
    assert state["interrupt_seen"] is True
    assert state["hold_kept"] is True
    assert state["played_during_hold"] is False
    assert state["gen1_replaced"] is True
    assert state["active_generation"] == "gen2"
    assert state["gen_permission"] == "permit_gen"
    assert state["audio_permission"] == "permit_audio"
