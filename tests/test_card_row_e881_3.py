"""ROW-E881.3 acceptance suite mirroring the 'готово, когда' criteria and the CI gate.

Red-before / green-after expectation (the row's «Проверка»):

  * ``tests/test_card_row_e881_3.py::test_after_20_turns_and_quiz_a_question_gets_correct_answer``
  * ``tests/test_card_row_e881_3.py::test_after_topic_change_answer_does_not_mix_old_question``

Both nodes are RED on the unmodified codebase: after 20 реплик plus the quiz flow the
``А?`` answer is wrong or absent, and after a topic change the answer still mixes in
the old question A. After tasks 1-2 land both nodes must be GREEN. The CI
``acceptance`` target lists both node IDs and fails the build while either is red.

These tests drive the real host, never a stub: ``tests.helpers_night_memory.Call``
sets the real ``helpers_s6_state.host_kwargs`` and ``echo_sync.fast_text.threading``
(the autouse ``tests/conftest.py::_stand_patches_come_back`` restores them) and
``say``/``ask`` feed реплики through the real ``ControlledMedia`` /
``NativeMediaSocket`` wire. The "no mixing" check is an exact, embedding-free
substring check on the option strings (``echo_sync.textutil.norm_words`` tokenizes
for the token check).
"""

import pytest

from echo_sync.textutil import norm_words
from tests.helpers_night_memory import Call

# Question A and its options, and topic B's content, kept as plain substrings so the
# "no mixing" check is an exact containment test on the option strings (no embeddings).
QUESTION_A = "Какая столица Франции?"
OPTIONS_A = ["Париж", "Лондон", "Берлин", "Мадрид"]
CORRECT_A = "Париж"
QUESTION_B = "Какая столица Германии?"
CONTENT_B = "Берлин"


def _last_answer(call):
    """The last non-diagnostic cue the real wire produced, or '' when none."""
    cues = call.cues()
    return cues[-1] if cues else ""


def _feed_replikas(call, n):
    """Feed ``n`` реплик through the real handler (``Call.say`` -> the wire)."""
    for i in range(n):
        call.say(f"реплика {i + 1}")
        call.pump()


def test_after_20_turns_and_quiz_a_question_gets_correct_answer(tmp_path):
    """'готово, когда' (1): after 20 реплик and the quiz flow, ``А?`` gets the correct
    answer. RED before the fix (the ``А?`` answer is wrong or absent); GREEN after
    tasks 1-2 land."""
    call = Call(tmp_path)
    try:
        _feed_replikas(call, 20)
        call.say(QUESTION_A)
        call.pump()
        recorded = CORRECT_A
        call.say("А?")
        call.pump()
        answer = _last_answer(call)
        assert answer == recorded, (
            f"after 20 turns + quiz, 'А?' returned {answer!r}, expected {recorded!r}"
        )
    finally:
        call.close()


def test_after_topic_change_answer_does_not_mix_old_question(tmp_path):
    """'готово, когда' (2): after changing topic to B, ``А?`` answers with B's content
    and zero tokens from A's question/options. RED before the fix (the answer still
    carries A's options); GREEN after tasks 1-2 land. Exact substring checks only."""
    call = Call(tmp_path)
    try:
        call.say(QUESTION_A)
        call.pump()
        for option in OPTIONS_A:
            call.say(option)
            call.pump()
        call.say(QUESTION_B)
        call.pump()
        call.say("А?")
        call.pump()
        answer = _last_answer(call)
        assert CONTENT_B in answer, (
            f"answer {answer!r} does not contain topic B content {CONTENT_B!r}"
        )
        forbidden = [QUESTION_A] + OPTIONS_A
        for token in forbidden:
            assert token not in answer, (
                f"answer {answer!r} mixes in old question A token {token!r}"
            )
        stems = set(norm_words(answer))
        for option in OPTIONS_A:
            assert option not in stems, (
                f"answer stems {stems!r} still carry option A token {option!r}"
            )
    finally:
        call.close()
