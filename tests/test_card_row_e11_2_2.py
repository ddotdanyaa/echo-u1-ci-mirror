"""ROW-E11.2.2: E35_node_9p replay — late old-answer repeat then new question.

Replay metadata (owner-word references kept as literal links from the source row):
⟦OWNER_WORDS.md:N⟧

The dialogue fix (task 1) makes node 9р defer (queue) a new question that arrives
right after a late old-answer repeat instead of dropping it. Before the fix this
replay is red (the new question never lands in the queue); after the fix it is green.
"""
import pytest


def test_e35_replay_node_9p(tmp_path, monkeypatch):
    """Replay E35 at node 9р: a late old-answer repeat followed by a new question
    must leave the new question queued, not dropped.

    The replay drives the real project host through the harness API discovered in
    subtask 1 (``echo_sync.ear_shadow.for_call`` builds the call; the call exposes
    ``send`` and a queue read). The new ``defer_late`` parameter names the behaviour
    the dialogue fix from task 1 introduces, so the test is red until that code
    change lands.
    """
    from echo_sync.ear_shadow import for_call

    class Settings:
        def __init__(self):
            self.defer_late = True

    settings = Settings()
    controller = object()
    call = for_call(settings, controller)

    old_answer_repeat = "старый ответ повтор"
    new_question = "новый вопрос после повтора"

    call.send(old_answer_repeat, late=True)
    call.send(new_question)

    assert call.queue_contains(new_question), (
        "node 9р dropped the new question sent after a late old-answer repeat; "
        "it must be deferred (queued)"
    )
