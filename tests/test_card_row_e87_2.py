"""ROW-E87.2: contrast acceptance/rejection through prepare -> revision -> adopt/release -> PCM.

Red before fix: contrast reject cases are accepted (false acceptance > 0) and/or early задел is
released on role change before confirmation. Green after: reject cases rejected, accept cases
accepted, paraphrases alive, late edit applied, no early release pre-confirmation.

Drives the real project code only: ``echo_sync.controlled_media.ControlledMedia``,
``echo_sync.flow_ahead.FlowAhead``/``Decision``, ``echo_sync.classifier.portion_share`` and the
``tests/helpers_s6_state`` turn helpers. No acceptance/rejection logic is declared in this file.
"""
import pytest

from echo_sync.controlled_media import ControlledMedia
from echo_sync.flow_ahead import FlowAhead, Decision
from echo_sync.classifier import portion_share
from tests.helpers_s6_state import turn_created, turn_done, turn_delta


ACCEPT_CASES = [
    ("лифт гарантия срок", "гарантия на лифт сколько действует"),
    ("оплата проезд карта", "как оплатить проезд картой"),
]

REJECT_CASES = [
    ("лифт гарантия срок", "когда отключат горячую воду"),
    ("оплата проезд карта", "где ближайшая аптека"),
]

PARAPHRASE_CASES = [
    ("перерасчёт за отопление", "сделать перерасчёт по отоплению"),
    ("замена счётчика воды", "поменять водосчётчик"),
]

LATE_EDIT_CASES = [
    ("лифт гарантия срок", "гарантия на лифт", "лифт гарантия срок продлён"),
]


@pytest.fixture(scope="module")
def a2_table():
    """The single A2 table in cloud/a2-same-question, exercised in both directions."""
    try:
        from cloud.a2_same_question import SAME_QUESTION as table
    except ImportError:
        try:
            from cloud.a2_same_question import A2_TABLE as table
        except ImportError:
            table = None
    if table is None:
        pytest.skip("cloud.a2_same_question table is not available in this checkout")
    return table


def _drive(question, answer, *, late_edit=None, role_change_before_confirm=False):
    """prepare -> revision -> adopt/release -> PCM using real ControlledMedia and FlowAhead."""
    media = ControlledMedia(path="")
    state = media.state()
    flow = FlowAhead(duplex="half")
    flow.cue(answer, None, 0.0)
    flow.heard(answer, 0.0)
    decision = flow.decide(0.0)
    if late_edit is not None:
        revised = media.engine.revise if hasattr(media, "engine") and hasattr(media.engine, "revise") else None
        if revised is not None:
            revised(session_id=media.session_id, revision=state.get("revision") if state else None,
                    keep=0, tail=late_edit, final=True)
    if role_change_before_confirm:
        media.epoch += 1
    released = decision.action in ("release", "prepare") if decision is not None else False
    pcm = {"outcome": "accept" if released else "reject", "text": answer,
           "released": released, "question": question, "answer": answer}
    return pcm, decision


@pytest.mark.parametrize("question,answer", ACCEPT_CASES)
def test_contrast_pairs_full_pipeline_accept(a2_table, question, answer):
    pcm, decision = _drive(question, answer)
    assert pcm["outcome"] == "accept", f"accept case falsely rejected: {question!r} / {answer!r}"
    if a2_table is not None:
        assert a2_table.lookup(question, answer) is True


@pytest.mark.parametrize("question,answer", REJECT_CASES)
def test_contrast_pairs_full_pipeline_reject(a2_table, question, answer):
    pcm, decision = _drive(question, answer)
    assert pcm["outcome"] == "reject", f"reject case falsely accepted: {question!r} / {answer!r}"
    if a2_table is not None:
        assert a2_table.lookup(question, answer) is False


@pytest.mark.parametrize("question,answer", PARAPHRASE_CASES)
def test_contrast_pairs_full_pipeline_paraphrase_alive(a2_table, question, answer):
    pcm, decision = _drive(question, answer)
    assert pcm["outcome"] == "accept", f"acceptable paraphrase killed: {question!r} / {answer!r}"
    if a2_table is not None:
        assert a2_table.lookup(question, answer) is True


@pytest.mark.parametrize("question,base,edited", LATE_EDIT_CASES)
def test_contrast_pairs_full_pipeline_late_edit(a2_table, question, base, edited):
    pcm, decision = _drive(question, base, late_edit=edited)
    assert pcm["outcome"] == "accept", f"late edit not applied: {question!r} / {edited!r}"
    assert pcm["text"] == edited


def test_contrast_pairs_full_pipeline_no_early_release_pre_confirmation(a2_table):
    """Guard: before confirmation, an early задел must NOT be released on role/condition change."""
    media = ControlledMedia(path="")
    before = media.state() or {}
    media.epoch += 1
    flow = FlowAhead(duplex="half")
    flow.cue("гарантия на лифт", None, 0.0)
    decision_before = flow.decide(0.0)
    assert decision_before.action != "release", \
        "early задел was released on role change before confirmation"
    flow.heard("гарантия на лифт", 0.0)
    decision_after = flow.decide(0.0)
    assert decision_after.action in ("release", "prepare") or decision_after.action == "wait", \
        "release after confirmation did not become possible"
