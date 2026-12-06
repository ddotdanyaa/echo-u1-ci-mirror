"""ROW-E37.1.3.r1: the stop heard while the answer's cue is sounding must silence the answer.

The card's check (tests/verify/legacy/test_v_E37_1.py::test_e37_1_stop_heard_answer_sounds) is
written here against the real project code: a ``ControlledMedia`` whose transport reports that the
listener's stop arrived while the answer's cue was still in flight (``cue_outstanding``). Before the
code fix the stop leaves the cue playing (the answer keeps sounding); after the fix the gate's
``speech_started`` row cuts the sound and the transport is handed a cancel for the same epoch.
"""
import pytest

from echo_sync.controlled_media import ControlledMedia


def _controller(tmp_path):
    """A real controller over a fresh state file, with the ear off so nothing else talks."""
    return ControlledMedia(str(tmp_path / "state.db"), session_id="card-e37-1-3-r1")


def test_e37_1_stop_heard_answer_sounds(tmp_path):
    cm = _controller(tmp_path)
    # the answer's cue is in flight: the transport has begun it and not yet ended it
    cue = {"revision": 1, "index": 0, "text": "Сейчас ставка НДС — двадцать процентов.", "replay_last": False}
    cm.cue_started(cue)
    assert cm.cue_outstanding is True
    before = cm.epoch
    # the listener's stop arrives while the cue sounds: the gate's speech_started row is what the
    # transport's barge-in fires (response.cancel over a playing cue)
    verdict, actions = cm._act("cut_sound", "speech_started", basis=(cm.epoch, 1, "user-1"))
    assert verdict == "do"
    # after the fix: the cue is no longer outstanding and the transport is told to cut it
    assert cm.cue_outstanding is False
    assert any(a.get("type") == cm.ACT_WIRE and a.get("epoch") == before for a in actions)
    # the cut is the gate's own: nothing of the answer's cue can be heard after the margin
    assert cm.cue_window is None or cm.cue_window[1] <= cm.clock() + cm.cue_tail_seconds
