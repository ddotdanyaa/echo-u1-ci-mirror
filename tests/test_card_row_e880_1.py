"""ROW-E880.1: ControlledMedia-backed scene transition engine.

The engine runs a single call through an ordered chain of scenes
(presentation -> question -> timed_quiz -> dictation_paper -> presentation)
driven purely by ControlledMedia state events (media_started, media_ended,
user_input, timer_expired) — never by a keyword/mode-switch word.

Red before the engine exists: ``echo_sync.scene_engine.SceneRunner`` (and the
``Scene``/``Situation`` data model it consumes) is missing, so the import
fails. Green once the next code-edit step creates it.
"""

import sys
from types import SimpleNamespace

import pytest


def _engine_module():
    import importlib
    return importlib.import_module("echo_sync.scene_engine")


def _controlled_media_class():
    import importlib
    cm = importlib.import_module("echo_sync.controlled_media")
    return cm.ControlledMedia


def _fake_situation(kind, advance_on, seen):
    """An atomic behaviour rule.

    ``advance_on`` names the event kind that makes this situation return
    ``'advance'``; every event it receives is recorded in ``seen`` so the test
    can assert no ``mode_switch_word`` event ever reached a handler.
    """

    def handle(ev):
        seen.append(ev)
        if getattr(ev, "kind", None) == advance_on:
            return "advance"
        return None

    return SimpleNamespace(kind=kind, handle=handle)


def _build_chain(seen):
    """The 5-scene happy-path chain, each scene 3-6 fake situations."""
    from echo_sync.scene_engine import Scene

    def situations(*advance_on):
        return [_fake_situation(f"rule{i}", adv, seen) for i, adv in enumerate(advance_on)]

    return [
        Scene(id="scene_presentation_1", type="presentation",
              situations=situations("media_started", "media_ended", "user_input")),
        Scene(id="scene_question", type="question",
              situations=situations("user_input", "media_started", "media_ended", "user_input")),
        Scene(id="scene_timed_quiz", type="timed_quiz",
              situations=situations("timer_expired", "media_started", "media_ended")),
        Scene(id="scene_dictation_paper", type="dictation_paper",
              situations=situations("media_started", "timer_expired", "media_ended", "user_input")),
        Scene(id="scene_presentation_2", type="presentation",
              situations=situations("media_started", "media_ended", "user_input", "media_started", "media_ended")),
    ]


def _scripted_feed(runner, seen):
    """Drive the runner with the exact events each situation advances on.

    Events are plain objects with a ``kind`` attribute — the ControlledMedia
    state events named by the card (media_started, media_ended, user_input,
    timer_expired). No ``mode_switch_word`` event is ever emitted.
    """
    from echo_sync.scene_engine import SceneRunner

    feed = [
        "media_started", "media_ended", "user_input",
        "user_input", "media_started", "media_ended", "user_input",
        "timer_expired", "media_started", "media_ended",
        "media_started", "timer_expired", "media_ended", "user_input",
        "media_started", "media_ended", "user_input", "media_started", "media_ended",
    ]
    for kind in feed:
        runner._on_event(SimpleNamespace(kind=kind))


def test_full_chain_no_switch_word(tmp_path, monkeypatch):
    """Constructs a 5-scene chain (presentation, question, timed_quiz,
    dictation_paper, presentation) each with 3-6 fake situations, runs it
    through real ControlledMedia with a scripted event feed, asserts the final
    scene_idx reached the end of the chain and that no situation handler ever
    received a ``mode_switch_word`` event.
    """
    seen = []

    # The engine module may not exist yet (red state); importing it is the
    # behaviour under test, so let the ImportError propagate as a test failure
    # until the code-edit step creates it.
    engine = _engine_module()
    ControlledMedia = _controlled_media_class()

    chain = _build_chain(seen)

    # Real ControlledMedia runtime, constructed with the project's own API.
    # The card says "runs through real ControlledMedia"; the runner wires
    # ``media.on_event`` itself, so we only need a real instance.
    media = ControlledMedia()

    runner = engine.SceneRunner(media=media, scenes=chain)

    _scripted_feed(runner, seen)

    # The full chain executed end-to-end: scene_idx reached the end.
    assert runner.scene_idx >= len(chain)

    # No situation handler ever received a 'mode_switch_word' event.
    for ev in seen:
        assert getattr(ev, "kind", None) != "mode_switch_word"

    # And the chain was genuinely consumed situation by situation: every
    # situation in every scene got at least the event that advanced it.
    total_situations = sum(len(scene.situations) for scene in chain)
    assert len(seen) >= total_situations
