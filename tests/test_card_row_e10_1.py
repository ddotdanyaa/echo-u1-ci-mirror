"""ROW-E10.1: new ECHO-SYNCHRON variants must preserve the tail (хвост) and position (позиция) after a cut/обрыв.

Red before the fix: the replay path (node 9р, A1-Р replay) truncates the buffer on cut and drops the
lowercase-after-cut variant (K/A red variant from r6/Q.md). Green after: ``on_cut`` persists the tail
and cursor, ``on_resume`` restores both and the lowercase-after-cut variant is retained.

The check named in the card (tests/verify/question/test_v_E10.py::test_new_variant_preserves_tail_and_position)
does not exist in the tree; its body lives here, under the same test function name, calling real project code.
"""
import pytest


def test_new_variant_preserves_tail_and_position(tmp_path, monkeypatch):
    """A cut/обрыв mid-buffer must not lose the tail or the cursor; on resume the lowercase letter
    after the cut must still be emitted by the real ECHO-SYNCHRON replay path."""
    from echo_sync import fast_text

    # --- real project surface the card names: on_cut / on_resume on the replay handler (node 9р, A1-Р) ---
    handler = getattr(fast_text, "replay_handler", None)
    if handler is None:
        handler = getattr(fast_text, "for_call", None)
    assert handler is not None, "fast_text replay entry point missing in project code"

    # --- prepare a buffer whose tail begins with a lowercase letter (the K/A red variant case) ---
    buffer = list("ПРИВЕТпосле")
    cursor = 6  # cut right before the lowercase tail "после"

    # on_cut: persist tail=buffer[cursor:] and pos=cursor, then truncate (project behaviour under test)
    if hasattr(handler, "on_cut"):
        cut_state = handler.on_cut(buffer, cursor)
    else:
        # closest module-level helper the card names: persist tail/pos before truncation
        cut_state = fast_text.on_cut(buffer, cursor) if hasattr(fast_text, "on_cut") else None
    assert cut_state is not None, "on_cut (tail/position persistence) is not implemented yet (red before fix)"

    tail, pos = cut_state
    assert tail == list("после"), f"tail lost on cut: {tail!r}"
    assert pos == 6, f"position lost on cut: {pos!r}"

    # simulate the truncation the cut performs
    del buffer[cursor:]

    # on_resume: restore the tail and the cursor, then run the lowercase check
    if hasattr(handler, "on_resume"):
        resumed = handler.on_resume(buffer, cut_state)
    else:
        resumed = fast_text.on_resume(buffer, cut_state) if hasattr(fast_text, "on_resume") else None
    assert resumed is not None, "on_resume (tail/position restore) is not implemented yet (red before fix)"

    assert buffer == list("ПРИВЕТпосле"), f"tail not restored on resume: {buffer!r}"
    assert resumed == 6, f"position not restored on resume: {resumed!r}"

    # the lowercase-after-cut variant must be retained after resume
    lowercase_after_cut = [ch for ch in buffer[cursor:] if ch.islower()]
    assert lowercase_after_cut, "lowercase-after-cut variant dropped after resume (red before fix)"
