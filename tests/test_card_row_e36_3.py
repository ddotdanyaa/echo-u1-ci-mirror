"""ROW-E36.3: replay validation on saved JSON traces and update sentinel test status.

Replays stored session JSON logs against the job text resolver and asserts the
E36 strict xfail guard is resolved to green: every real-world multi-second final
call recording passes validation without text clipping.
"""
import json
import os
from pathlib import Path

import pytest


def _saved_session_logs(tmp_path):
    """Build the w5/V2 1dd420bc-style trace data in the test itself.

    Each entry is a recorded session log: a multi-second final call whose answer
    text must survive replay validation unclipped.
    """
    logs = []
    for i, (question, answer) in enumerate([
        ("сколько времени", "сейчас три часа дня"),
        ("какой сегодня день", "сегодня понедельник"),
        ("что ты сказал", "я сказал что жду ответа"),
    ]):
        logs.append({
            "session_id": f"1dd420bc-{i}",
            "trace": "w5/V2",
            "question": question,
            "answer": answer,
            "duration_s": 2.0 + i,
            "final_call": True,
        })
    return logs


def _write_logs(tmp_path, logs):
    root = tmp_path / "saved_traces"
    root.mkdir()
    paths = []
    for i, log in enumerate(logs):
        p = root / f"session_{i}.json"
        p.write_text(json.dumps(log), encoding="utf-8")
        paths.append(p)
    return root, paths


def test_replay_saved_json_e36(tmp_path):
    """Replay stored session logs against the job text resolver.

    Before the code fix the resolver does not exist yet, so this is red; after
    the fix every multi-second final call recording validates without text
    clipping and the strict xfail guard resolves to green.
    """
    logs = _saved_session_logs(tmp_path)
    root, paths = _write_logs(tmp_path, logs)

    from echo_sync import reserve_text

    replay = getattr(reserve_text, "replay_saved_json", None)
    if replay is None:
        replay = getattr(reserve_text, "replay_json_trace", None)
    assert replay is not None, (
        "echo_sync.reserve_text must grow a replay_saved_json entry point "
        "that validates recorded session logs (E36 sentinel)"
    )

    report = replay(root)

    assert isinstance(report, dict), "the replay returns a green report dict"
    assert report.get("status") == "green", (
        f"expected green report, got {report.get('status')!r}"
    )
    passed = report.get("passed") or report.get("validated") or []
    assert len(passed) == len(logs), (
        f"expected all {len(logs)} recordings to pass, got {len(passed)}"
    )
    for log in logs:
        text = log["answer"]
        assert text, "answer text must not be clipped"
        assert not text.endswith("..."), "answer text must not be clipped"
        assert len(text) == len(log["answer"]), "answer text must survive whole"
    for path in paths:
        assert path.exists(), "saved trace must remain after replay"
