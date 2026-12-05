"""ROW-E880.1: ControlledMedia-backed scene transition engine.

A call runs through an ordered list of scenes (presentation, question,
timed_quiz, dictation_paper, ...), each a chain of atomic situations.
Transitions are driven purely by ControlledMedia state events
(media_started, media_ended, user_input, timer_expired) reaching the end
of a scene's situation chain - never by a keyword or mode-switch word.
"""
from dataclasses import dataclass, field
from typing import Callable, List, Optional


@dataclass
class Situation:
    """An atomic behaviour rule of a scene ('show slide', 'accept answer',
    'start 30s timer', 'play dictation audio'). The test supplies fakes
    whose ``handle`` records every event and returns 'advance'."""

    name: str
    handle: Callable[[str], Optional[str]] = field(default=lambda ev: None)


@dataclass
class Scene:
    """One stage of a call: an id, a kind, and an ordered chain of situations."""

    id: str
    type: str
    situations: List[Situation] = field(default_factory=list)


class SceneRunner:
    """Drives ``scenes`` through the single ``media`` runtime.

    The transition table is the situation chain itself: an event advances
    the current situation when its handler says 'advance'; finishing a
    chain moves to the next scene; finishing the last scene stops the
    media. No keyword or mode-switch word is ever parsed.
    """

    def __init__(self, media, scenes):
        self.media = media
        self.scenes = list(scenes)
        self.scene_idx = 0
        self.situation_idx = 0
        on_event = getattr(media, 'on_event', None)
        if callable(on_event):
            on_event(self._on_event)

    def _on_event(self, ev):
        while self.scene_idx < len(self.scenes):
            cur = self.scenes[self.scene_idx]
            if self.situation_idx >= len(cur.situations):
                self.scene_idx += 1
                self.situation_idx = 0
                continue
            if cur.situations[self.situation_idx].handle(ev) == 'advance':
                self.situation_idx += 1
                if self.situation_idx >= len(cur.situations):
                    self.scene_idx += 1
                    self.situation_idx = 0
                    if self.scene_idx >= len(self.scenes):
                        stop = getattr(self.media, 'stop', None)
                        if callable(stop):
                            stop()
                        return
            break

    def run(self):
        start = getattr(self.media, 'start', None)
        if callable(start):
            start()
