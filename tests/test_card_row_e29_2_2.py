"""ROW-E29.2.2: counter-examples (English / complete Russian) must NOT be held or vetoed.

RED before Task 1 (counter-examples are wrongly held), GREEN after the code fix:
the real echo_sync path lets these inputs pass through unchanged, sets no hold
flag and does not invoke ``_release_wait``.
"""
import pytest

from echo_sync import reserve_text


ENGLISH_SAMPLES = [
    "What time is it",
    "The quick brown fox jumps over the lazy dog",
    "Hello, how are you today",
]

COMPLETE_RUSSIAN_SAMPLES = [
    "Который час",
    "Сегодня хорошая погода и мы пойдём гулять в парк",
    "Я полностью закончил говорить свою фразу",
]


@pytest.fixture
def no_hold_spy(monkeypatch):
    """Replace ``_release_wait`` on the real module with a spy that records calls."""
    calls = []
    real = getattr(reserve_text, "_release_wait", None)

    def spy(*args, **kwargs):
        calls.append((args, kwargs))
        if real is not None:
            return real(*args, **kwargs)

    monkeypatch.setattr(reserve_text, "_release_wait", spy)
    return calls


@pytest.mark.parametrize("text", ENGLISH_SAMPLES)
def test_counterexamples_not_held_english(text, no_hold_spy):
    hold = {}
    out = reserve_text.pass_through(text, hold)
    assert out == text
    assert hold == {}
    assert no_hold_spy == []


@pytest.mark.parametrize("text", COMPLETE_RUSSIAN_SAMPLES)
def test_counterexamples_not_held_russian_complete(text, no_hold_spy):
    hold = {}
    out = reserve_text.pass_through(text, hold)
    assert out == text
    assert hold == {}
    assert no_hold_spy == []
