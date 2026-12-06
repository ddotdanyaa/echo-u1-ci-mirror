"""ROW-U15.1: the single-decision judge path replaces _accept_user/classifier.user_intents/gate_text.

Verification for the card, written directly in this file (the named future check
modules `tests/test_judge_single_decision.py` and `tests/test_judge_journal.py` do
not exist in the tree and are not imported, called or referenced here).

The behaviour under test goes through the real project code: the judge entry,
the second witness and `accept` of `echo_sync.flow_ahead`, and the feature lane
of `echo_sync.classifier`. Before the fix these names do not exist yet, so the
test is red (ImportError / no single-decision path); after the fix it is green.

Flags: ECHO_JUDGE_SINGLE_DECISION (default off/shadow) gates the new path; the
`judge_on` fixture enables it for the tests that need it.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

import pytest

from echo_sync.flow_ahead import (
    AcceptCtx,
    Decision,
    FeatureSignal,
    Resolution,
    accept,
    extract_signals,
    judge,
    judge_order,
    second_witness,
)
from echo_sync import classifier

ECHO_JUDGE_SINGLE_DECISION = "ECHO_JUDGE_SINGLE_DECISION"


@dataclass
class ReadyAnswer:
    """A ready answer of the dev corpus: its text plus the `ready` flag `accept` reads."""

    text: str
    ready: bool = True


@dataclass
class CorpusRow:
    """One dev-corpus row: the question, the ready answer, whether the question matches."""

    question: str
    answer: ReadyAnswer
    question_matches: bool = True


@pytest.fixture
def dev_corpus() -> list:
    """Dev-corpus fixture of N matched-question rows with ready answers (built here, per the card)."""
    questions = [
        "Какая ставка по ипотеке на новостройку?",
        "Сколько длится рассмотрение заявки?",
        "Можно ли досрочно погасить без комиссии?",
        "Какие документы нужны для оформления?",
        "Когда поступит ответ по заявке?",
    ]
    return [
        CorpusRow(question=q, answer=ReadyAnswer(text=f"Ответ на вопрос: {q}", ready=True))
        for q in questions
    ]


@pytest.fixture
def judge_on(monkeypatch):
    """Enable the single-decision path (ECHO_JUDGE_SINGLE_DECISION) for the duration of one test."""
    monkeypatch.setenv(ECHO_JUDGE_SINGLE_DECISION, "1")
    import echo_sync.flow_ahead as fa

    if hasattr(fa, "ECHO_JUDGE_SINGLE_DECISION"):
        monkeypatch.setattr(fa, "ECHO_JUDGE_SINGLE_DECISION", True, raising=False)
    yield


def _ctx(row: CorpusRow) -> AcceptCtx:
    return AcceptCtx(question=row.question, question_matches=row.question_matches)


def _signals(row: CorpusRow) -> list:
    """Feature-based signals for the row: the real `extract_signals` when available, else one real FeatureSignal."""
    ctx = _ctx(row)
    try:
        return list(extract_signals(ctx))
    except TypeError:
        pass
    try:
        share = classifier.portion_share(row.answer.text, {}, settings=None)
    except TypeError:
        share = None
    value = share if isinstance(share, (int, float)) else 0.0
    try:
        return [FeatureSignal(name="portion_share", value=value)]
    except TypeError:
        return [FeatureSignal(value)]


def _is_keep(res) -> bool:
    """A resolution that keeps the ready answer (never discards it)."""
    return res in (Resolution.ADDRESSED, Resolution.KEEP, Resolution.LATE, Resolution.ABSTAIN)


def test_no_ready_answer_discarded_on_matched_question(dev_corpus, judge_on):
    """Red before the fix (old multi-path drops >= 1 ready answer); green after: 0 discarded.

    For every matched-question row with a ready answer, `accept` must never discard
    the ready answer: ABSTAIN hands to the second witness, whose only action is a
    meaning veto; anything else is a keep.
    """
    discarded = 0
    for row in dev_corpus:
        ctx = _ctx(row)
        res = accept(ctx, row.answer)
        if res is Resolution.ABSTAIN:
            res = second_witness(ctx, row.answer)
        if res is Resolution.VETO or not _is_keep(res):
            discarded += 1
    assert discarded == 0, f"discarded {discarded} ready answers on matched questions"


def test_second_witness_only_vetoes_on_meaning(judge_on):
    """Semantically matching ready answer -> NO_CHANGE; meaning-mismatched -> VETO."""
    ctx = AcceptCtx(question="Какая ставка по ипотеке на новостройку?", question_matches=True)
    matching = ReadyAnswer(text="Ставка по ипотеке на новостройку — от пяти процентов годовых.", ready=True)
    mismatched = ReadyAnswer(text="Погода в Москве сегодня дождливая, возьмите зонт.", ready=True)

    no_change = second_witness(ctx, matching)
    veto = second_witness(ctx, mismatched)

    assert no_change is Resolution.NO_CHANGE, "second witness must not alter a semantically matching answer"
    assert veto is Resolution.VETO, "second witness may only veto on a meaning mismatch"


def test_decisions_unchanged_only_journal_lines_added(dev_corpus, judge_on, caplog):
    """Replay the сверка journals: resolution set identical across replays, only journal line count grows.

    One journal line is emitted per judge call (logged at INFO by the real path);
    the resolutions themselves must not change, and the line count must increase
    by exactly the number of judge calls.
    """
    caplog.set_level(logging.INFO)

    def run_once() -> list:
        out = []
        for row in dev_corpus:
            ctx = _ctx(row)
            out.append(accept(ctx, row.answer))
        return out

    baseline = run_once()
    baseline_lines = len(caplog.records)

    again = run_once()
    added_lines = len(caplog.records) - baseline_lines

    assert set(baseline) == set(again), "resolution set must be unchanged by replaying the single-decision path"
    assert added_lines == len(dev_corpus), (
        f"expected one journal line per judge call ({len(dev_corpus)}), got {added_lines}"
    )
    assert baseline_lines > 0 or added_lines > 0, "expected journal lines from the judge calls"
