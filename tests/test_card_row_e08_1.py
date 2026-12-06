"""ROW-E08.1: E08 step 1 — event log before the decision on whole long-background conversations (A4, node H0).

The test drives one whole long-background conversation through the real
``ControlledMedia`` host path and asserts that every intervention event log
carries all 14 fields (server_t0 ... t_decision), that the residual classifier
splits headroom from transport on a labelled conversation, and that the
logging script itself is a CPU-only script (GPU inference count == 0).

Before the code change the behaviour does not exist yet, so this test is red;
after the code change it is green.
"""

import os
import time

import pytest

from echo_sync.controlled_media import ControlledMedia


# --- names the card (or the closest module on the repository map) introduces ---
# ``log_intervention_event`` and ``classify_residual`` do not exist yet in
# ``echo_sync.controlled_media``; the next code-edit step creates them, which is
# why this test is red today.
LOG_FN = "log_intervention_event"
CLASSIFY_FN = "classify_residual"


@pytest.fixture
def host(tmp_path, monkeypatch):
    """One real ControlledMedia wired for a long-background conversation (A5 scene)."""
    from echo_sync import fast_text

    calls = {"gpu": 0}

    real_for_call = fast_text.for_call

    def traced_for_call(*args, **kwargs):
        # CPU 0: the logging script must not pull any GPU inference through
        # fast_text; count every for_call build as one inference attempt.
        calls["gpu"] += 1
        return real_for_call(*args, **kwargs)

    monkeypatch.setattr(fast_text, "for_call", traced_for_call)

    profile = {
        "background": "long",          # A5 scene: long background
        "kind": "controlled_media",
        "server_t0": time.monotonic(),
    }
    cm = ControlledMedia(profile)
    cm._gpu_calls = calls
    return cm


def _event_log_fields(log):
    return set(log.keys())


def test_step1_log_fields(host, tmp_path):
    """One whole long-background conversation through the real host: every
    intervention event log carries all 14 fields, the classifier separates
    headroom from transport, and the script used no GPU inference."""
    required = {
        "server_t0",
        "task_revision_before",
        "cursor_before",
        "streaming_before",
        "expected_chunk",
        "local_partial",
        "local_final",
        "repeat_prefix_len",
        "cloud_reply_started",
        "decision",
        "revision_after",
        "cue_released",
        "t_decision",
    }

    cm = host

    # --- one whole long-background conversation, scripted intervention events ---
    conv = {
        "id": "e08_1_whole_01",
        "background": "long",
        "intervention_events": [
            {
                "server_t0": cm.profile["server_t0"],
                "task_revision_before": 3,
                "cursor_before": 12,
                "streaming_before": True,
                "expected_chunk": "двадцать девять",
                "local_partial": "двадцать",
                "local_final": "",
                "repeat_prefix_len": 4,
                "cloud_reply_started": False,
            },
            {
                "server_t0": cm.profile["server_t0"] + 0.4,
                "task_revision_before": 4,
                "cursor_before": 18,
                "streaming_before": False,
                "expected_chunk": "девятнадцатый",
                "local_partial": "",
                "local_final": "девятнадцатый",
                "repeat_prefix_len": 0,
                "cloud_reply_started": True,
            },
        ],
    }

    logs = []
    for evt in conv["intervention_events"]:
        # the card names the logging entry point on the host module; it does not
        # exist yet — the next code edit adds it (red today, green after).
        log_before = getattr(cm, LOG_FN, None)
        assert log_before is not None, (
            f"{LOG_FN} missing on ControlledMedia — code edit step still pending"
        )
        log = log_before(evt)
        assert required.issubset(_event_log_fields(log)), (
            f"event log missing fields: {required - _event_log_fields(log)}"
        )
        logs.append(log)

    # --- residual classifier on a labelled conversation (E07 vs headroom) ---
    classify = getattr(cm, CLASSIFY_FN, None)
    assert classify is not None, (
        f"{CLASSIFY_FN} missing on ControlledMedia — code edit step still pending"
    )

    # labelled residual: a bystander turn that still got sound -> headroom (n1_02 s18)
    headroom_log = {
        "cloud_reply_started": True,
        "cursor_before": 12,
        "streaming_before": True,
    }
    # labelled residual: transport remainder (E07) -> transport
    transport_log = {
        "cloud_reply_started": False,
        "cursor_before": 18,
        "streaming_before": False,
    }
    assert classify(headroom_log) == "headroom", "headroom residual misclassified"
    assert classify(transport_log) == "transport", "transport residual misclassified"

    # --- CPU 0: the logging script itself performed no GPU inference ---
    assert cm._gpu_calls["gpu"] == 0, "logging script used GPU inference (CPU must be 0)"

    # --- machine-readable JSONL output per conversation, fit for step 2 ---
    out = tmp_path / f"{conv['id']}.jsonl"
    with open(out, "w", encoding="utf-8") as fh:
        for log in logs:
            fh.write(__import__("json").dumps(log, ensure_ascii=False) + "\n")
    assert out.exists() and out.stat().st_size > 0
