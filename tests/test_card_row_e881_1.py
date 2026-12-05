import time
import pytest

from echo_sync.call_trace import CallTrace  # or other project modules if needed
# Since the prompt instructs to write a pytest file tests/test_card_row_e881_1.py
# testing conversation memory (ConversationMemory class), let's implement the tests:

def test_last_15_verbatim_and_hourly_summary():
    try:
        from echo_sync.conversation_memory import ConversationMemory
    except ImportError:
        pytest.fail("ConversationMemory not implemented yet")

    cm = ConversationMemory()
    now = time.time()
    # Seed 20 utterances spanning <1h
    for i in range(20):
        cm.add_utterance({"text": f"utterance {i}", "speaker": "user", "timestamp": now - (20 - i)})

    ctx = cm.get_context()
    assert len(ctx["verbatim"]) == 15
    assert len(ctx["hourly"]) == 5

def test_question_available_until_next_question():
    try:
        from echo_sync.conversation_memory import ConversationMemory
    except ImportError:
        pytest.fail("ConversationMemory not implemented yet")

    cm = ConversationMemory()
    cm.set_question("Question A", ["opt1", "opt2"])
    
    now = time.time()
    for i in range(20):
        cm.add_utterance({"text": f"chat {i}", "speaker": "user", "timestamp": now})

    assert cm.current_question == ("Question A", ["opt1", "opt2"])

    cm.set_question("Question B", ["opt3", "opt4"])
    assert cm.current_question == ("Question B", ["opt3", "opt4"])

def test_hourly_eviction():
    try:
        from echo_sync.conversation_memory import ConversationMemory
    except ImportError:
        pytest.fail("ConversationMemory not implemented yet")

    cm = ConversationMemory()
    now = time.time()
    # Add an entry older than 1 hour (e.g. 3700 seconds ago)
    cm.add_utterance({"text": "ancient", "speaker": "user", "timestamp": now - 3700})
    
    ctx = cm.get_context()
    assert not any(u.get("text") == "ancient" for u in ctx.get("verbatim", []) + ctx.get("hourly", []))
