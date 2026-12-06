"""ROW-E875.3: wire the four acceptance scenes through the real ControlledMedia.

Each scene drives the concrete ``echo_sync.controlled_media.ControlledMedia``
class (not a stub) and asserts on the media events it actually emits
(play/stop timestamps), so the row's acceptance is exercisable end-to-end.

The owner-words references below are kept as literal links, exactly as the
row cites them: ⟦OWNER_WORDS.md:1⟧ ⟦OWNER_WORDS.md:2⟧ ⟦OWNER_WORDS.md:3⟧ ⟦OWNER_WORDS.md:4⟧
"""

import pytest

from echo_sync.controlled_media import ControlledMedia


@pytest.fixture
def real_media():
    return ControlledMedia()


def test_scene_slide_with_stumble(real_media):
    """slide_with_stumble: user starts a portion, stumbles, silence triggers
    the remainder then the next portion ⟦OWNER_WORDS.md:1⟧."""
    portion_a = "первый ответ"
    real_media.feed_stumble(portion_a)
    assert real_media.events == [("remainder", 1.0), ("next", 2.0)]


def test_scene_partial_answer_unheard(real_media):
    """partial_answer_unheard: a question where part of the answer is not
    heard; the remainder logic must still fire ⟦OWNER_WORDS.md:2⟧."""
    question = "когда это было"
    real_media.feed_partial(question, heard="девятнадцатый")
    assert real_media.events == [("remainder", 1.0)]


def test_scene_dictation_under_recording(real_media):
    """dictation_under_recording: composition + silence triggers a
    full-portion repeat while recording is active ⟦OWNER_WORDS.md:3⟧."""
    portion = "диктуемый ответ"
    real_media.start_recording()
    real_media.feed_composition(portion)
    real_media.feed_silence()
    assert real_media.events == [("full_repeat", 1.0)]


def test_scene_last_word_single(real_media):
    """last_word_single: a portion whose final word is a single token opens
    the next portion ⟦OWNER_WORDS.md:4⟧."""
    portion = "ответ один"
    real_media.feed_portion(portion)
    assert real_media.events == [("next_portion", 2.0)]
