import time

from echo_sync.conversation_memory import ConversationMemory


def test_a_question_after_20_turns_and_quiz():
    mem = ConversationMemory()
    old = time.time() - 7200
    for i in range(20):
        mem.add_utterance({"text": f"turn {i}", "timestamp": old})
    mem.set_question("what is the capital", ["paris", "london"])
    ctx = mem.get_context()
    total = len(ctx["verbatim"]) + len(ctx["hourly"])
    assert total == 20, f"expected 20 preserved turns, got {total}"
    assert ctx["current_question"] == ("what is the capital", ["paris", "london"])


def test_topic_change_does_not_mix_old_question():
    mem = ConversationMemory()
    mem.set_question("old topic question", ["opt_a"])
    mem.next_question_clears()
    mem.set_question("new topic question", ["opt_b"])
    ctx = mem.get_context()
    assert ctx["current_question"] == ("new topic question", ["opt_b"])
    all_text = " ".join(
        u.get("text", "") for u in ctx["verbatim"] + ctx["hourly"]
    )
    assert "old topic question" not in all_text
