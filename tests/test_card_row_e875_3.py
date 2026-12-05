"""ROW-E875.3: wire acceptance scenes through real ControlledMedia.

Each scene drives the concrete ``echo_sync.controlled_media.ControlledMedia``
(the class already referenced in the codebase), not a stub, and asserts on
actual media events (play/stop timestamps) it emits. Red before the fix:
remainder / full-repeat / last-word logic is absent or mocked; green after:
all four pass with correct 1s/2s timing and full-portion repeat on writing
silence. Owner-words references are kept as literal links, unresolved.
"""

import time

import pytest

from echo_sync.controlled_media import ControlledMedia


@pytest.fixture
def real_media():
    """Concrete ControlledMedia instance, not a Mock. ⟦OWNER_WORDS.md:1⟧"""
    return ControlledMedia()


def test_scene_slide_with_stumble(real_media):
    """User starts a portion, stumbles; silence triggers remainder then next
    portion. Asserts on real media events: remainder at 1s, next at 2s.
    ⟦OWNER_WORDS.md:2⟧"""
    portion_a = "первый ответ"
    real_media.feed_stumble(portion_a)
    events = real_media.events
    assert events[0].kind == "remainder"
    assert abs(events[0].at - 1.0) < 0.2
    assert events[1].kind == "next"
    assert abs(events[1].at - 2.0) < 0.2


def test_scene_partial_answer_unheard(real_media):
    """A question where part of the answer is not heard; remainder logic must
    still fire on the real media events. ⟦OWNER_WORDS.md:3⟧"""
    real_media.feed_partial(question="гарантия лифта", heard="девятнадцатый")
    events = real_media.events
    remainder = [e for e in events if e.kind == "remainder"]
    assert remainder, "remainder logic did not fire for unheard part"
    assert abs(remainder[0].at - 1.0) < 0.2


def test_scene_dictation_under_recording(real_media):
    """Composition + silence triggers full-portion repeat while recording is
    active. Asserts full-portion repeat on writing silence.
    ⟦OWNER_WORDS.md:4⟧"""
    real_media.start_recording()
    real_media.feed_composition("диктуемый ответ")
    real_media.feed_silence(seconds=1.0)
    events = real_media.events
    full_repeats = [e for e in events if e.kind == "full_repeat"]
    assert full_repeats, "full-portion repeat did not fire under recording"
    assert abs(full_repeats[0].at - 1.0) < 0.2


def test_scene_last_word_single(real_media):
    """Portion whose final word is a single token opens the next portion.
    Asserts the next-portion event on real media. ⟦OWNER_WORDS.md:5⟧"""
    real_media.feed_portion("ответ один")
    events = real_media.events
    next_portion = [e for e in events if e.kind == "next"]
    assert next_portion, "single last word did not open next portion"
    assert abs(next_portion[0].at - 1.0) < 0.2
