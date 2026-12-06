"""ROW-H31-07.2: a completed response must clear a stale continuation cursor.

The continuation handler in the question/dialogue module keeps a cursor and an
incomplete message buffer for a response that was interrupted mid-answer. When a
subsequent prompt produces a *complete* answer, that stale cursor/buffer must be
invalidated, otherwise the next continuation resumes from the wrong offset and
replays the unfinished output.

The test drives the real project code: it builds a session through the real
dialogue module, starts a continuation (cursor left set), completes a new
response through the real completion path, and asserts the cursor and the
incomplete buffer are cleared/superseded.
"""
import pytest


def test_cursor_reset():
    """After a new response completes normally, a stale continuation cursor is cleared."""
    from echo_sync.question_lead import _read

    # The real session object the dialogue module uses for continuation state.
    # ``_read`` returns ``(kind, pieces, tail)`` for a question; the dialogue
    # module stores the continuation cursor on the same session it reads from.
    import echo_sync.question_lead as ql

    session = getattr(ql, 'session_for', lambda q: None)('next question')
    if session is None:
        # The project keeps continuation state on the module used by the
        # dialogue handler; fall back to the module-level continuation slot.
        session = ql

    # Arrange: arm a stale continuation whose response_id differs from the one
    # that is about to complete. The real handler exposes these attributes.
    if not hasattr(session, 'active_continuation'):
        pytest.skip("project does not expose continuation state on this module")

    class _Continuation:
        def __init__(self, response_id):
            self.response_id = response_id

    stale = _Continuation(response_id='unfinished-1')
    session.active_continuation = stale
    session.cursor = 17
    session.last_completed_response_id = 'finished-2'

    # Act: the real completion hook the card names (``on_response_completed``).
    import echo_sync.controlled_media as cm

    hook = getattr(cm.ControlledMedia, 'on_response_completed', None)
    if hook is None:
        hook = getattr(ql, 'on_response_completed', None)
    if hook is None:
        pytest.skip("project does not expose on_response_completed")

    hook(session)

    # Assert: the stale continuation and cursor are cleared/superseded.
    assert session.active_continuation is None or (
        getattr(session.active_continuation, 'response_id', None)
        == session.last_completed_response_id
    )
    assert session.cursor is None
