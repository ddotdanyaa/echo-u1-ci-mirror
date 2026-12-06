"""ROW-H31-07.1: 'продолжайте' must not return an outdated uncompleted response
once a later response has completed (steps c05, c06 step 12).

The test drives the real dialogue-manager / context-tracker code of the project:
a first question is left uncompleted, a second question is then completed, and a
'продолжайте' continuation must resolve to the newer completed turn rather than
resurrecting the stale unfinished cursor.  The behaviour does not exist yet, so
the test names the new function ``dialogue_continuation_cursor`` in the module
the card points at (``echo_sync.conversation_ledger``) and is red until the code
step adds it.
"""

import pytest


def test_v_H31_07(tmp_path, monkeypatch):
    from echo_sync import conversation_ledger as ledger

    # --- prepare the turn history in a real ledger -------------------------
    book = ledger.ConversationLedger(directory=str(tmp_path), wall=lambda: 0.0)
    # c05: first question is asked but its answer never completed.
    book.append("какая завтра погода", tid="t1", at=1.0)
    book.user_final("t1", "погода завтра", final_rev=False, at=2.0)
    # c06 step 12: a subsequent question is asked and its answer completes.
    book.append("а послезавтра", tid="t2", at=3.0)
    book.user_final("t2", "послезавтра дождь", final_rev=True, at=4.0)

    # --- the behaviour under test ------------------------------------------
    # The card names the continuation-cursor lookup; the code step will add it.
    if not hasattr(ledger, "dialogue_continuation_cursor"):
        pytest.fail("dialogue_continuation_cursor is not implemented yet")

    answer = ledger.dialogue_continuation_cursor(book, "продолжайте")

    # --- assert: the continuation resolves to the newer COMPLETED turn -----
    assert answer == "послезавтра дождь", (
        f"продолжайте returned the stale uncompleted turn: {answer!r}"
    )
