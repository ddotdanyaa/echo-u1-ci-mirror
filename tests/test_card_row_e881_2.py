"""ROW-E881.2: conversation memory wired into answer generation.

After 20 turns + a quiz, the clarification trigger 'А?' resolves to the
correct (current) answer; after a topic change the reply does not mix in
the old question.
"""
import pytest

from echo_sync.conversation_memory import ConversationMemory
from echo_sync.answer_handler import handle_input


@pytest.fixture()
def memory():
    return ConversationMemory()


def test_a_question_after_20_turns_and_quiz(memory):
    correct = "42"
    for i in range(20):
        memory.add_utterance("user", "реплика %d" % (i + 1))
        memory.add_utterance("assistant", "ответ %d" % (i + 1))
    memory.set_question("Сколько будет 6*7?", ["40", "42", "44"])
    reply = handle_input("А?")
    assert reply == correct


def test_topic_change_does_not_mix_old_question(memory):
    memory.set_question("Столица Франции?", ["Лондон", "Париж", "Берлин"])
    memory.add_utterance("user", "смена темы")
    memory.add_utterance("assistant", "понял")
    memory.set_question("Сколько будет 6*7?", ["40", "42", "44"])
    reply = handle_input("А?")
    assert "42" in reply
    for old in ("Париж", "Лондон", "Берлин"):
        assert old not in reply
