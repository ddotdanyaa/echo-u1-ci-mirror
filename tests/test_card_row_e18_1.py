"""ROW-E18.1: utterance & context handler for clarifications and objections (E18).

Why/example prompts and implicit yes/no questions (no question mark) must extract
the exact user intent, and T07 erroneous objections must preserve the raw user
utterance in context. The test drives the real project host/functions; the
behaviour does not exist yet, so this is red until the code change lands.
"""

import pytest


def test_utterance_context_parsing(tmp_path):
    """why/example and implicit yes/no prompts extract the exact user intent."""
    from echo_sync import user_intents

    if not hasattr(user_intents, "utterance_context"):
        pytest.fail("echo_sync.user_intents.utterance_context is not implemented yet")

    cases = [
        ("почему?", "why"),
        ("Почему это так?", "why"),
        ("приведи пример", "example"),
        ("Пример можно?", "example"),
        ("да", "yes"),
        ("нет", "no"),
        ("Да, конечно", "yes"),
        ("Нет, не надо", "no"),
    ]
    for text, expected in cases:
        got = user_intents.utterance_context(text)
        assert got == expected, f"{text!r}: expected {expected!r}, got {got!r}"

    # T07: a raw erroneous-objection utterance is preserved verbatim in context.
    raw = "это не то, что я просил"
    ctx = user_intents.utterance_context(raw, objection=True)
    assert ctx["raw"] == raw
    assert ctx["kind"] == "objection"
