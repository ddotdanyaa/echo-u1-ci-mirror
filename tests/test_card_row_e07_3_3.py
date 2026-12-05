"""Card ROW-E07.3.3: the E07.3 verdict file must carry the four acceptance items.

Red before the fix: the file is absent or any of the four items is missing.
Green after: all four items are present and no server-side fix is claimed.
"""
import re
from pathlib import Path

import pytest

VERDICT = Path(__file__).resolve().parent.parent / "E07_3_VERDICT.md"

# (a) exactly one verdict: a supported setting OR a single concrete fix with a place.
VERDICT_SETTING = "поддерживаемая настройка"
VERDICT_FIX = "конкретная правка"

# (b) exactly one minimal protocol trial.
TRIAL_MARKER = "минимальная проба"

# (c) what will produce the answer when there is none.
ANSWER_MARKER = "что даст ответ"

# (d) the physical gate stays unknown; a text replay does not close it.
UNKNOWN_GATE = "physical gate remains unknown; text replay insufficient"

# §5.2: no server-side fix is commissioned for this row.
SERVER_FIX_CLAIM = re.compile(r"серверн(ая|ой|ую|ом|ых)\s+правк(а|и|у|ой|е)", re.IGNORECASE)


@pytest.fixture(scope="module")
def verdict_text():
    if not VERDICT.is_file():
        pytest.fail(f"{VERDICT} is absent: ROW-E07.3.3 verdict not written")
    return VERDICT.read_text(encoding="utf-8")


def test_e073_verdict_file_exists(verdict_text):
    assert VERDICT.is_file(), f"missing verdict file: {VERDICT}"


def test_e073_verdict_exactly_one_verdict(verdict_text):
    """(a) exactly one of the two verdict forms, and a fix names its place."""
    has_setting = VERDICT_SETTING in verdict_text
    has_fix = VERDICT_FIX in verdict_text
    assert has_setting or has_fix, "no verdict: neither a supported setting nor a concrete fix"
    assert not (has_setting and has_fix), "more than one verdict form in the file"
    if has_fix:
        places = re.findall(r"[A-Za-zА-Яа-я0-9_./-]+::[A-Za-zА-Яа-я0-9_./-]+", verdict_text)
        assert places, "concrete fix names no place"


def test_e073_verdict_one_minimal_trial(verdict_text):
    """(b) exactly one minimal protocol trial: what to run, which log line, which diagnosis code."""
    count = verdict_text.count(TRIAL_MARKER)
    assert count == 1, f"expected exactly one minimal trial, found {count}"
    assert "Microphone started:" in verdict_text, "trial does not name the log line to wait for"
    for code in ("mic_gap", "ready_verdict", "input_state"):
        assert code in verdict_text, f"trial does not name diagnosis code {code!r}"


def test_e073_verdict_what_gives_answer(verdict_text):
    """(c) when there is no answer, the file says exactly what will give it."""
    assert ANSWER_MARKER in verdict_text, "no 'what gives the answer' line"
    assert "iPhone" in verdict_text, "answer-giver does not name the iPhone run with the route toggle"


def test_e073_verdict_unknown_gate_line(verdict_text):
    """(d) the physical gate stays unknown and is not closed by a text replay."""
    assert UNKNOWN_GATE in verdict_text, "missing explicit unknown-gate line"


def test_e073_verdict_no_server_fix_claimed(verdict_text):
    """§5.2: no server-side fix is commissioned for this row; the client is not rebuilt."""
    without_negation = verdict_text.replace("серверной правки нет", "").replace("серверная правка не заявлена", "")
    assert not SERVER_FIX_CLAIM.search(without_negation), "verdict claims a server-side fix"
    assert "клиент не пересобирается" in verdict_text or "клиент не пересобран" in verdict_text, (
        "verdict does not state the client is not rebuilt"
    )
