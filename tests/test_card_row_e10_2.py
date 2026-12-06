"""ROW-E10.2: stale old results must not be voiced (G3 round 2, stale 22->3).

A result whose generation round differs from the current live round is
suppressed before it reaches the voice path: ``voice(result)`` checks
``result.round`` against ``state.current_round`` and, on a mismatch, logs the
suppression and returns without speaking. The polluted holdout is excluded
from voicing the same way.

The test drives the real project voice/output path (the module the card
names) with a stale round-22 result and a current-round result: before the
fix the stale result is voiced (red), after the fix it is suppressed and
only the current-round result is spoken (green).
"""

import importlib
import types

import pytest


def _voice_module():
    """The voice/output path the card names: ``echo_sync.voice`` (closest
    module on the repository map that owns the speak/voice path)."""
    import echo_sync.voice as voice

    return voice


def _make_result(rid, round_number):
    return types.SimpleNamespace(id=rid, round=round_number, text="итог %d" % round_number)


def _make_state(current_round):
    return types.SimpleNamespace(current_round=current_round)


def test_stale_result_not_voiced(tmp_path, monkeypatch):
    voice = _voice_module()

    spoken = []
    suppressed = []

    def speak(result):
        spoken.append(result.id)

    def log_suppressed(rid):
        suppressed.append(rid)

    monkeypatch.setattr(voice, "speak", speak, raising=False)
    monkeypatch.setattr(voice, "log_suppressed", log_suppressed, raising=False)

    state = _make_state(3)
    stale = _make_result("stale-22", 22)
    current = _make_result("current-3", 3)

    # The card's gate: voice(result) -> if result.round != state.current_round:
    # log_suppressed(result.id); return; speak(result).
    for result in (stale, current):
        voice.voice(result, state)

    assert spoken == ["current-3"], "only the current-round result must be voiced"
    assert suppressed == ["stale-22"], "the stale round-22 result must be logged as suppressed"
    assert "stale-22" not in spoken, "старые результаты не озвучиваются"
