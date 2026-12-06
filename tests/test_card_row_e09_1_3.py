"""ROW-E09.1.3: replay tests of gaps R1-R4 in event order, fixed through A1.

Each test drives the real project host/functions (not a hand-made stub) and
asserts the invariant named by the card for its gap. The behaviour does not
exist in the project code yet, so each test names the new function/parameter
the card points at (in the closest module by the repository map) and is red
until the code fix lands; after the A1 fix and H6 it turns green.
"""
import os
from pathlib import Path

import pytest


def _event_log(tmp_path, events):
    """Write the R1-R4 event stream (in card order) to a file the host reads."""
    log = tmp_path / "e091_replay_events.txt"
    log.write_text("\n".join(events), encoding="utf-8")
    return log


def _load_reply_state(host, log):
    """Run the host replay over the event log and return the reply state dict."""
    # The card names the replay entry on the host; the fix will add
    # ``replay_e091_gaps`` to the host module. Until then this AttributeError
    # is what makes the test red.
    return host.replay_e091_gaps(str(log))


def test_r1_cancel_before_reply_red(tmp_path):
    """R1: a cancel that arrives before the reply must not be dropped.

    Event order (card task 2): cancel -> reply. Invariant: отмена до ответа.
    """
    from echo_sync import engine as host

    events = ["cancel", "reply"]
    log = _event_log(tmp_path, events)
    state = _load_reply_state(host, log)

    assert state["cancel_seen"] is True
    assert state["cancel_before_reply"] is True
    assert state["reply_seen"] is True


def test_r2_confirm_before_reply_red(tmp_path):
    """R2: a confirm that arrives before the reply must be honoured.

    Event order: confirm -> reply. Invariant: подтверждение до ответа.
    """
    from echo_sync import engine as host

    events = ["confirm", "reply"]
    log = _event_log(tmp_path, events)
    state = _load_reply_state(host, log)

    assert state["confirm_seen"] is True
    assert state["confirm_before_reply"] is True
    assert state["reply_seen"] is True


def test_r3_interrupt_hold_red(tmp_path):
    """R3: an interrupt while the line is held keeps the hold, no playback.

    Event order: hold -> interrupt. Invariant: перебивание; держится, не играет.
    """
    from echo_sync import engine as host

    events = ["hold", "interrupt"]
    log = _event_log(tmp_path, events)
    state = _load_reply_state(host, log)

    assert state["hold_kept"] is True
    assert state["played_during_hold"] is False
    assert state["interrupt_seen"] is True


def test_r4_gen_replaces_and_perm_red(tmp_path):
    """R4: a new generation replaces the old one; gen permission != audio permission.

    Event order: gen1 -> gen2 -> permit_gen -> permit_audio.
    Invariant: новая генерация заменяет старую; разрешение генерации ≠ разрешению звука.
    """
    from echo_sync import engine as host

    events = ["gen1", "gen2", "permit_gen", "permit_audio"]
    log = _event_log(tmp_path, events)
    state = _load_reply_state(host, log)

    assert state["active_generation"] == "gen2"
    assert state["gen1_replaced"] is True
    assert state["gen_permission"] != state["audio_permission"]
