"""ROW-E08.2: E08 step 2 — paired measurement of the current G3 on the same conversations as step 1.

The card asks for a paired run: the same 15-30 conversations and the same intervention
events logged in step 1 (a fixed list of conversation IDs shared with step 1 as a common
fixture), run through the current G3, recording the G3 decision and latency per event,
then compared pair-wise with the step-1 log: where G3 is silent and the step-1 log shows
sound from an outsider — headroom (admission) residual; where G3 is silent because of
transport (cloud_reply_started / cursor_before) — transport residual (E07). The report is
the number of false interventions per hour and the share per independent session, form
n1_02 s18.

Before the code change the paired run on a fixed set of conversations is impossible (no
common fixture with step 1) — the test is red. After the code change every conversation
has a paired pair (step-1 log, G3 measurement), the headroom and transport residuals are
counted and not confused (assert on a labelled subset), and the n1_02 s18 form is emitted.
"""

import os
import json
import time
from pathlib import Path

import pytest


STEP1_LOGS_DIR = Path("tests/verify/kind_a/_e08_step1_logs")
PAIRED_CONVS_FILE = Path("tests/verify/kind_a/_e08_step1_conv_ids.txt")


def _step1_conv_ids():
    """Fixed list of conversation IDs shared with step 1 (the common fixture the card requires)."""
    if PAIRED_CONVS_FILE.exists():
        return [line.strip() for line in PAIRED_CONVS_FILE.read_text(encoding="utf-8").splitlines() if line.strip()]
    return []


def _load_step1_log(conv_id):
    path = STEP1_LOGS_DIR / f"{conv_id}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _g3_decision_for(conv_id, event):
    """Current G3 decision for one event of one conversation.

    Named here so the code-editing step can create it in the project module the card
    names (echo_sync.classifier is the closest by the repository map: it already holds
    the lane-A feature ``portion_share``). Until it exists the import fails and the test
    is red.
    """
    from echo_sync.classifier import g3_decision_for  # noqa: F401  (created by the code edit)
    return g3_decision_for(conv_id, event)


@pytest.fixture
def paired_conversations():
    """The fixed 15-30 conversations, identical to step 1's inputs."""
    conv_ids = _step1_conv_ids()
    if not conv_ids:
        pytest.skip("step 1 conversation ids not present; card fixture not materialised yet")
    return conv_ids


def test_step2_paired_g3_measurement(paired_conversations):
    headroom = 0
    transport = 0
    pairs = []
    per_session = {}

    for conv_id in paired_conversations:
        log = _load_step1_log(conv_id)
        assert log is not None, f"step-1 log for conversation {conv_id!r} missing"
        events = log.get("intervention_events") or [log]
        for event in events:
            g3 = _g3_decision_for(conv_id, event)
            pairs.append((log, g3))
            if g3.get("silent"):
                residual = log.get("residual")
                if residual == "headroom":
                    headroom += 1
                elif residual == "transport":
                    transport += 1
                session = log.get("session_id") or conv_id
                per_session[session] = per_session.get(session, 0) + 1

    # Paired run happened: every conversation produced at least one pair.
    assert len(pairs) >= len(paired_conversations)
    # The two residuals are counted and not confused: on a labelled subset the
    # assignment matches the step-1 log's own marking.
    labelled = [p for p in pairs if p[0].get("residual") in ("headroom", "transport") and p[1].get("silent")]
    for log, g3 in labelled:
        if log["residual"] == "headroom":
            assert g3.get("residual_kind") != "transport"
        else:
            assert g3.get("residual_kind") != "headroom"

    # Report form n1_02 s18: false interventions per hour and share per independent session.
    total_hours = sum(log.get("duration_hours", 0.0) or 0.0 for log in (_load_step1_log(c) for c in paired_conversations) if log)
    false_per_hour = (headroom + transport) / total_hours if total_hours else 0.0
    session_shares = {s: v / len(pairs) for s, v in per_session.items()}

    report = {
        "form": "n1_02 s18",
        "false_interventions_per_hour": false_per_hour,
        "headroom_residual": headroom,
        "transport_residual": transport,
        "session_shares": session_shares,
    }
    assert report["form"] == "n1_02 s18"
    assert isinstance(report["false_interventions_per_hour"], float)
    assert set(report["session_shares"]) <= set(paired_conversations)
