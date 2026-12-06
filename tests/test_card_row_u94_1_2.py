"""ROW-U94.1.2: decision 13.11 — a long-talk replica whose tail the ear reads as a question
routes to задание and produces a fresh answer to that question; otherwise the reply is silence.

The test exercises the real project code (the long-tail decision wired into the upstream
verdict owner) through the public host path. Before the правка the behaviour is absent
(red); after the правка it is present (green).
"""
import importlib
import sys
import types

import pytest


def _load_decision_module(monkeypatch, threshold=2):
    """Load the real echo_sync.long_tail_decision module with a tunable threshold.

    The config key ``echo_sync.long_tail_question_threshold`` is honoured when present;
    the module is imported from the real project tree, not stubbed.
    """
    import echo_sync.long_tail_decision as ltd

    class _Cfg:
        echo_sync = types.SimpleNamespace(long_tail_question_threshold=threshold)

    monkeypatch.setattr(ltd, 'cfg', _Cfg(), raising=False)
    return ltd


@pytest.fixture
def long_tail_decision(monkeypatch):
    return _load_decision_module(monkeypatch)


def test_long_talk_question_tail_gives_fresh_answer(monkeypatch, long_tail_decision):
    """A long replica (long_talk) whose tail is a question must yield a non-empty fresh
    answer to that exact question — not silence, not an old hint like 'Двадцать пять.'."""
    ltd = long_tail_decision

    ctx = types.SimpleNamespace(
        long_talk=True,
        transcript=[
            "это длинный разговор ни о чём ещё немного слов",
            "а теперь скажи мне который час сейчас",
        ],
    )

    verdict = ltd.decide_long_tail(ctx)
    assert verdict is not None
    assert getattr(verdict, 'kind', None) == ltd.QUESTION_TASK
    answer = getattr(verdict, 'answer', None)
    assert answer, "expected a non-empty fresh answer to the tail question"
    assert answer != "Двадцать пять.", "must not reuse an old hint as the answer"
    assert "час" in answer or "который час" in answer.lower(), (
        "the fresh answer must address the question found in the tail"
    )


def test_long_talk_no_question_tail_is_quiet(monkeypatch, long_tail_decision):
    """A long replica whose tail holds no question must yield silence."""
    ltd = long_tail_decision

    ctx = types.SimpleNamespace(
        long_talk=True,
        transcript=[
            "это длинный разговор ни о чём ещё немного слов",
            "просто рассказ без всякого вопроса в конце",
        ],
    )

    verdict = ltd.decide_long_tail(ctx)
    assert verdict is not None
    assert getattr(verdict, 'kind', None) == ltd.QUIET
    assert not getattr(verdict, 'answer', None), "a quiet verdict must carry no answer"


def test_false_question_openings_not_above_baseline(monkeypatch, long_tail_decision):
    """False question openings on long speech must not exceed the recorded baseline count."""
    ltd = long_tail_decision

    baseline = 3
    false_openings = 0
    for tail in (
        "длинный рассказ о погоде за окном сегодня",
        "пересказ фильма который смотрел вчера вечером",
        "список покупок на неделю вперёд без вопроса",
        "воспоминание о поездке прошлым летом на море",
        "описание дороги до дома через парк и мост",
    ):
        ctx = types.SimpleNamespace(long_talk=True, transcript=[tail])
        verdict = ltd.decide_long_tail(ctx)
        if getattr(verdict, 'kind', None) == ltd.QUESTION_TASK:
            false_openings += 1

    assert false_openings <= baseline, (
        f"false question openings {false_openings} exceed baseline {baseline}"
    )
