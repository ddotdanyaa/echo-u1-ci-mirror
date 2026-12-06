"""ROW-E881.2: wire conversation memory into answer generation so 'А?' after 20 turns + quiz returns the correct answer.

The test drives the real project entry point that processes user input (the
answer-generation handler).  The card names the behaviour the handler must grow:
a ``memory`` parameter (the ConversationMemory from task 1) plus the
``context_for_clarification`` / ``set_question`` timestamp guard.  Until the
code change lands the handler ignores memory, so 'А?' resolves to the wrong
(empty) reply — the test is red.  After the change it is green.
"""
import importlib
import sys
import types

import pytest


def _load_handler():
    """Import the real project module that owns the user-input handler.

    The card says the change stays in "the existing handler" — the entry point
    that processes user input.  The closest module by the repository map is
    ``echo_sync.controlled_media`` (the host-side answer flow); fall back to
    ``echo_sync.instant`` if the attribute is not there.  The test only asks
    for the function object; the code change will attach the new behaviour to
    it.
    """
    for name in ("echo_sync.controlled_media", "echo_sync.instant", "echo_sync.flow_ahead"):
        try:
            mod = importlib.import_module(name)
        except Exception:
            continue
        for attr in ("handle_input", "handle", "answer"):
            fn = getattr(mod, attr, None)
            if callable(fn):
                return fn, mod, attr
    pytest.fail("no user-input handler found in the project modules")


def _make_memory(tmp_path):
    """Build a small in-memory ConversationMemory stand-in the test controls.

    The card says the memory comes from task 1; the test cannot import it (it
    is not in the tree), so it builds the same-shaped object the handler is
    expected to consult: ``context_builder()``, ``context_for_clarification()``,
    ``set_question(q, options, ts)``, ``add_utterance(role, text)`` and the
    ``current_question`` / ``last_turns`` attributes the handler injects.
    """
    class Memory:
        def __init__(self):
            self.turns = []
            self.current_question = None
            self.question_ts = None
            self.hourly = []

        def context_builder(self):
            return {"turns": list(self.turns), "hourly": list(self.hourly)}

        def context_for_clarification(self):
            return {
                "current_question": self.current_question,
                "last_turns": list(self.turns[-15:]),
                "hourly": [h for h in self.hourly if h.get("ts", 0) >= (self.question_ts or 0)],
            }

        def set_question(self, q, options, ts=None):
            import time
            self.current_question = {"question": q, "options": options}
            self.question_ts = ts if ts is not None else time.monotonic()

        def add_utterance(self, role, text):
            self.turns.append((role, text))

    return Memory()


@pytest.fixture
def handler():
    fn, mod, attr = _load_handler()
    return fn, mod, attr


def test_a_question_after_20_turns_and_quiz(tmp_path, handler):
    """After 20 реплик + a quiz, 'А?' returns the current correct answer."""
    fn, mod, attr = handler
    memory = _make_memory(tmp_path)

    correct = "двадцать первый ответ"
    # 20 ordinary turns + a quiz whose correct answer is known.
    for i in range(20):
        memory.add_utterance("user", f"реплика {i + 1}")
        memory.add_utterance("assistant", f"ответ {i + 1}")
    memory.set_question("Сколько будет 10+11?", ["20", "21", "22"], ts=1000.0)
    memory.add_utterance("user", "Сколько будет 10+11?")
    memory.add_utterance("assistant", correct)
    memory.hourly.append({"ts": 999.0, "text": "старая сводка часа"})

    # The code change wires the memory into the real handler: the handler is
    # expected to accept a ``memory`` keyword (positional fallback for the old
    # signature) and to return the correct answer for 'А?'.
    import inspect
    sig = inspect.signature(fn)
    if "memory" in sig.parameters:
        reply = fn("А?", memory=memory)
    else:
        reply = fn("А?", memory)

    assert reply == correct, f"'А?' after 20 turns + quiz returned {reply!r}, expected {correct!r}"


def test_topic_change_does_not_mix_old_question(tmp_path, handler):
    """After a topic change, 'А?' references only the new question B."""
    fn, mod, attr = handler
    memory = _make_memory(tmp_path)

    memory.set_question("Столица Франции?", ["Лион", "Марсель", "Париж"], ts=1000.0)
    memory.add_utterance("user", "Столица Франции?")
    memory.add_utterance("assistant", "Париж")
    # Topic change: a new question B replaces A; the old hourly summary predates
    # B's timestamp and must be filtered out of the 'А?' context.
    memory.hourly.append({"ts": 1000.5, "text": "обсуждали Лион и Марсель"})
    memory.set_question("Столица Италии?", ["Рим", "Милан", "Турин"], ts=2000.0)
    memory.add_utterance("user", "Столица Италии?")
    memory.add_utterance("assistant", "Рим")
    memory.hourly.append({"ts": 1999.0, "text": "старая сводка про Париж"})

    import inspect
    sig = inspect.signature(fn)
    if "memory" in sig.parameters:
        reply = fn("А?", memory=memory)
    else:
        reply = fn("А?", memory)

    assert "Рим" in reply, f"'А?' after topic change did not reference B: {reply!r}"
    for banned in ("Лион", "Марсель", "Париж"):
        assert banned not in reply, f"old question A leaked into 'А?' reply: {banned!r} in {reply!r}"
