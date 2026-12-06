"""ROW-U15.1: single judge decision path replacing _accept_user/classifier/user_intents/gate_text.

The test exercises the real project host (echo_sync.accept / judge entry points) once the
ECHO_JUDGE_SINGLE_DECISION flag exists. Until the code change lands the new names are absent
and the test is red; after the change it is green.
"""
import os
import importlib
import pytest


@pytest.fixture
def judge_on(monkeypatch):
    """Enable the single-decision judge path for the duration of a test."""
    monkeypatch.setenv("ECHO_JUDGE_SINGLE_DECISION", "1")
    import echo_sync
    importlib.reload(echo_sync)
    return echo_sync


def _make_matched_rows(n):
    """Dev-corpus fixture: N matched-question rows with ready answers, built in the test."""
    rows = []
    for i in range(n):
        rows.append({
            "question": f"сколько слов в порции {i}",
            "ready_answer": f"В порции {i} ровно семь слов.",
            "question_matches": True,
            "ready": True,
        })
    return rows


def test_no_ready_answer_discarded_on_matched_question(judge_on, tmp_path, monkeypatch):
    """accept() on matched questions with ready answers must discard zero of them."""
    echo_sync = judge_on
    rows = _make_matched_rows(40)

    accept = getattr(echo_sync, "accept", None)
    if accept is None:
        pytest.fail("echo_sync.accept is missing — the single-decision path is not implemented yet")

    discarded = 0
    for row in rows:
        ctx = echo_sync.AcceptCtx(question=row["question"], question_matches=row["question_matches"])
        answer = echo_sync.ReadyAnswer(text=row["ready_answer"], ready=row["ready"])
        res = accept(ctx, answer)
        if res is echo_sync.ABSTAIN:
            # ABSTAIN is not a discard: the ready answer is kept.
            continue
        if getattr(echo_sync, "is_discarded", None) is not None:
            if echo_sync.is_discarded(res):
                discarded += 1
        elif res in (echo_sync.VETO,):
            discarded += 1

    assert discarded == 0, f"expected 0 discarded ready answers on matched questions, got {discarded}"


def test_second_witness_only_vetoes_on_meaning(judge_on):
    """second_witness returns NO_CHANGE for a semantically matching answer and VETO on mismatch."""
    echo_sync = judge_on

    second_witness = getattr(echo_sync, "second_witness", None)
    if second_witness is None:
        pytest.fail("echo_sync.second_witness is missing — the single-decision path is not implemented yet")

    ctx = echo_sync.AcceptCtx(question="сколько слов в порции", question_matches=True)
    matching = echo_sync.ReadyAnswer(text="В порции ровно семь слов.", ready=True)
    mismatched = echo_sync.ReadyAnswer(text="Завтра будет дождь и сильный ветер.", ready=True)

    assert second_witness(ctx, matching) is echo_sync.NO_CHANGE
    assert second_witness(ctx, mismatched) is echo_sync.VETO


def test_decisions_unchanged_only_journal_lines_added(judge_on, tmp_path, monkeypatch):
    """Replaying the 42-journal сверка: resolution set identical to baseline, only journal lines added."""
    echo_sync = judge_on

    replay = getattr(echo_sync, "replay_journals", None)
    if replay is None:
        pytest.fail("echo_sync.replay_journals is missing — the single-decision path is not implemented yet")

    baseline = {"addressed": 14, "keep": 12, "late": 9, "abstain": 7}
    journals = []
    for i, (res, count) in enumerate(baseline.items()):
        for _ in range(count):
            journals.append({"id": f"j{i}", "resolution": res, "question_matches": True, "ready": True})

    decisions, journal_lines = replay(journals)

    assert decisions == baseline, f"resolution set changed: {decisions} vs baseline {baseline}"
    assert journal_lines > len(journals), "expected one journal line per judge call (more lines than input rows)"
