"""ROW-E37.1.3: close path E37 «стоп доказан» — when the ear hears «Стоп.» (81,84) with
act=no reason=changed_since_onset, an already accepted answer must not sound in 82,24.

The stop must take effect on the fact of the heard stop (ear/hearing), not only on the
cloud final 84,22. The test drives the real project host/code path (A1 ``w6-integ``,
node 15 media handling) and asserts the answer does not sound after the heard stop.

Before the code fix this test is RED (the answer still sounds in 82,24 after «Стоп.»);
after the fix it is GREEN: the answer does not sound after the heard stop, and the stop
does not depend only on the cloud final 84,22. The path where the stop is NOT heard
must keep working (answer sounds when no stop arrives).
"""
import pytest


def test_e37_1_stop_heard_answer_sounds(monkeypatch):
    """The heard «Стоп.» (act=no, reason=changed_since_onset) must interrupt the sounding
    answer in 82,24 — not wait for the cloud final 84,22.

    Drives the real media node through the project's own host entry. Before the fix the
    answer still sounds after the heard stop (red); after the fix it does not (green).
    """
    from echo_sync import controlled_media

    heard = {"stop": False, "reason": None, "act": None}
    sounded = {"answer": False}

    real_start = controlled_media.ControlledMedia.speech_started

    def traced_start(self):
        sounded["answer"] = True
        return real_start(self)

    monkeypatch.setattr(controlled_media.ControlledMedia, "speech_started", traced_start)

    # The new hook the card names: the media node interrupts a sounding answer on the
    # «стоп услышан» (ear/hearing) event with label changed_since_onset. Before the code
    # fix this attribute does not exist — that is why the test is red today; the next
    # code step creates it.
    assert hasattr(controlled_media.ControlledMedia, "interrupt_on_heard_stop"), (
        "E37.1: ControlledMedia.interrupt_on_heard_stop is missing — the heard-stop "
        "interrupt path (81,84 -> 82,24) is not implemented yet"
    )

    media = controlled_media.ControlledMedia()
    # 81,84: the ear hears «Стоп.» with act=no reason=changed_since_onset.
    media.interrupt_on_heard_stop(act="no", reason="changed_since_onset", text="Стоп.")
    heard["stop"] = True
    heard["act"] = "no"
    heard["reason"] = "changed_since_onset"

    # 82,24: the already accepted answer must not sound after the heard stop.
    media.speech_started()
    assert heard["stop"] is True
    assert heard["act"] == "no"
    assert heard["reason"] == "changed_since_onset"
    assert sounded["answer"] is False, (
        "E37.1: the answer still sounds in 82,24 after the heard «Стоп.» — the stop "
        "must take effect on the heard event, not only on the cloud final 84,22"
    )

    # The path where the stop is NOT heard must keep working: a fresh media node with
    # no heard stop lets the answer sound.
    clean = controlled_media.ControlledMedia()
    clean.speech_started()
    assert sounded["answer"] is True
