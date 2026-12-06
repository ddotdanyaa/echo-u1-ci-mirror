"""ROW-E880.1: ControlledMedia-backed scene transition engine.

A single call runs through an ordered chain of scenes
(presentation -> question -> timed_quiz -> dictation_paper -> presentation)
driven purely by ControlledMedia state events (media_started, media_ended,
user_input, timer_expired) — never by a keyword/mode-switch word.
"""

from dataclasses import dataclass, field


@dataclass
class Situation:
    """An atomic behaviour rule (e.g. 'show slide', 'accept answer')."""

    kind: str
    handle: object = None

    def handle(self, ev):
        if self.handle is not None:
            return self.handle(ev)
        return None


@dataclass
class Scene:
    """One scene in the chain: id, type, and an ordered list of situations."""

    id: str
    type: str  # presentation|question|timed_quiz|dictation_paper
    situations: list = field(default_factory=list)


class SceneGraph:
    """Holds an ordered list of scenes and a transition table driven purely
    by ControlledMedia state events — never by a keyword/mode-switch word."""

    def __init__(self, scenes):
        self.scenes = list(scenes)
        self.transitions = {}  # (scene_type, event_kind) -> next scene id


class SceneRunner:
    """Runs a chain of scenes through a real ControlledMedia runtime."""

    def __init__(self, media, scenes):
        self.media = media
        self.scenes = list(scenes)
        self.scene_idx = 0
        self.situation_idx = 0

    def _on_event(self, ev):
        if self.scene_idx >= len(self.scenes):
            return
        cur = self.scenes[self.scene_idx]
        if self.situation_idx >= len(cur.situations):
            return
        if cur.situations[self.situation_idx].handle(ev) == 'advance':
            self.situation_idx += 1
            if self.situation_idx >= len(cur.situations):
                self.scene_idx += 1
                self.situation_idx = 0
                if self.scene_idx >= len(self.scenes) and hasattr(self.media, 'stop'):
                    self.media.stop()

    def run(self):
        self.media.start()
