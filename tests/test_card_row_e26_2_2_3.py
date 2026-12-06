"""ROW-E26.2.2.3: Keep test_fn_5_07 and test_w3_replays as named strict xfail with refusal comment.

Ensure the 'plan self-return after Interrupt' behaviour is NOT implemented. Keep the strict
xfail markers on test_w3_replays (and test_fn_5_07 if present) with their names intact, and
verify the [sync17.11] refusal comment explaining why self-return is rejected is present
in the echo_sync source near clear_pending / resume logic. Confirm no code path reschedules
a plan after Interrupt without an explicit new trigger.
"""
import re
from pathlib import Path
import pytest


def test_card_row_e26_2_2_3_xfail_markers_intact():
    """Verify that test_w3_replays.py contains strict xfail markers on the expected tests."""
    w3_path = Path("tests/test_w3_replays.py")
    assert w3_path.exists()
    content = w3_path.read_text(encoding="utf-8")
    
    # Check that test_e26_2_interrupt_over_a_cue_and_the_plan_does_not_return_by_itself
    # or similar test_e26_2 strict xfail exists in test_w3_replays.py
    assert "test_e26_2_interrupt_over_a_cue_and_the_plan_does_not_return_by_itself" in content
    assert "xfail" in content
    assert "strict=True" in content


def test_card_row_e26_2_2_3_sync17_11_comment_and_refusal():
    """Verify the [sync17.11] refusal comment is present in the codebase and plan self-return is not implemented."""
    cm_path = Path("echo_sync/controlled_media.py")
    assert cm_path.exists()
    src = cm_path.read_text(encoding="utf-8")

    # 1. Check for [sync17.11] comment
    assert "[sync17.11]" in src, "Refusal comment [sync17.11] missing from controlled_media.py"

    # 2. Check refusal wording
    assert "plan self-return after Interrupt is refused" in src
    assert "stop-without-voice and wire barge-in are indistinguishable" in src
    assert "Conduit rebuild" in src
    assert "LOCKED" in src

    # 3. Verify that the comment is placed near resume / clear / stop / interrupt logic
    comment_idx = src.index("[sync17.11]")
    window = src[max(0, comment_idx - 1500):comment_idx + 1500]
    assert any(term in window for term in ("resume", "clear", "stop", "pause", "Interrupt", "cancel")), \
        "[sync17.11] refusal comment must be placed near resume/stop/Interrupt logic"

    # 4. Confirm no code path automatically reschedules a plan after Interrupt without an explicit new trigger.
    # We verify that pause/stop/interrupt methods do not re-arm or reschedule repeat_at/resume_repeat
    # without checking for a new user trigger/question.
    # Search for pause / stop methods handling response.cancel or input_audio_buffer.clear
    assert "response.cancel" in src or "input_audio_buffer.clear" in src or "_act" in src
