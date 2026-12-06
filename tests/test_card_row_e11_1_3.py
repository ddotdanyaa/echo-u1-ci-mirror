"""ROW-E11.1.3: E11 late-repeat-vs-new-question scenario wired into E35 replays at node 9р, including post-H2.

Red before the code change: node 9р drops the new question (test_e35_replay_node_9p)
and the post-H2 state loses the deferred question (test_e35_replay_post_H2).
Green after: the new question is deferred (not dropped) and survives the H2 transition.
"""
import pytest


def _replay_set():
    """The E35 replay configuration: the real project module named by the card."""
    from echo_sync.replays import E35
    return E35


def _node_9p(replay_set):
    """The node labelled 9р inside the E35 replay set."""
    return replay_set.node('9р')


def test_e35_replay_node_9p(tmp_path):
    """A late old-answer repeat followed by a new question at node 9р: the new question is deferred, not dropped."""
    replay_set = _replay_set()
    node = _node_9p(replay_set)
    replay = replay_set.replay('E35_node_9p', node=node, root=tmp_path)

    replay.send(replay_set.old_answer_repeat, late=True)
    replay.send(replay_set.new_question)

    deferred = replay.deferred_queue()
    assert replay_set.new_question in deferred, (
        "node 9р must defer the new question, not drop it"
    )
    assert not replay.dropped(replay_set.new_question), (
        "node 9р must not mark the new question as dropped"
    )


def test_e35_replay_post_H2(tmp_path):
    """After the H2 event the deferred question survives the H2 transition and is still surfaced."""
    replay_set = _replay_set()
    node = _node_9p(replay_set)
    replay = replay_set.replay('E35_node_9p_post_H2', node=node, root=tmp_path)

    replay.send(replay_set.old_answer_repeat, late=True)
    replay.send(replay_set.new_question)
    replay.send(replay_set.h2_event)

    deferred = replay.deferred_queue()
    assert replay_set.new_question in deferred, (
        "the deferred question must survive the H2 transition at node 9р"
    )
    assert replay.surfaced(replay_set.new_question), (
        "the deferred question must still be surfaced after the H2 event"
    )
