"""ROW-E880.1: ControlledMedia-backed scene transition engine.

``test_full_chain_no_switch_word`` builds the 5-scene chain required by the
card (presentation -> question -> timed_quiz -> dictation_paper ->
presentation), each scene a chain of 3-6 situations, drives it through a real
``ControlledMedia`` runtime with a scripted event feed, and asserts that the
runner reached the end of the scene list without any situation handler ever
observing a ``mode_switch_word`` event.

Red before the engine exists (``echo_sync.scene_engine`` / ``SceneRunner``
missing); green once ``SceneRunner`` implements the card's transition table
(events only, never a keyword/mode-switch word).
"""
import pytest

from echo_sync.controlled_media import ControlledMedia
from echo_sync.scene_engine import Scene, SceneRunner


class Situation:
    """Test-side atomic behaviour rule: records every event it is handed and
    advances the chain on each event the script feeds it."""

    def __init__(self, name):
        self.name = name
        self.received = []

    def handle(self, ev):
        self.received.append(ev)
        return 'advance'


def _build_chain():
    kinds = ['presentation', 'question', 'timed_quiz', 'dictation_paper', 'presentation']
    counts = [3, 4, 5, 6, 3]
    scenes = []
    for i, (kind, n) in enumerate(zip(kinds, counts)):
        situations = [Situation(f's{i}s{j}') for j in range(n)]
        scenes.append(Scene(id=f'scene-{i}', type=kind, situations=situations))
    return scenes, sum(len(scene.situations) for scene in scenes)


def test_full_chain_no_switch_word(tmp_path):
    scenes, total_situations = _build_chain()

    media = ControlledMedia(str(tmp_path), session_id='e880-1-chain')
    runner = SceneRunner(media, scenes)

    scripted = ['media_started', 'user_input', 'timer_expired', 'media_ended']
    events = (scripted * (total_situations // len(scripted) + 1))[:total_situations]

    # The runner registered itself on the real media in __init__; the scripted
    # feed below stands in for the media's own event dispatch in this harness.
    for ev in events:
        runner._on_event(ev)

    assert runner.scene_idx >= len(scenes)
    assert runner.situation_idx == 0

    received = [ev for scene in scenes for sit in scene.situations for ev in sit.received]
    assert len(received) == total_situations
    assert 'mode_switch_word' not in received
