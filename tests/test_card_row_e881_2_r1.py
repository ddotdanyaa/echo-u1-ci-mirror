"""ROW-E881.2.r1: перенос правки ROW-E881.2 на текущую claude/one.

Проверка (зелёная после правки кода проекта):
- tests/test_answer_echo.py::test_a_question_after_20_turns_and_quiz
- tests/test_answer_echo.py::test_topic_change_does_not_mix_old_question

Тест вызывает настоящий код проекта (echo_sync.conversation_memory.ConversationMemory)
через фикстуру no_lead из conftest.py; до правки кода нужного поведения ещё нет,
поэтому сейчас он красный.
"""

import pytest


def _twenty_turns_and_quiz(memory):
    """20 реплик + вопрос викторины: контекст не должен терять текущий вопрос."""
    for i in range(20):
        memory.add_utterance({"text": f"turn {i}", "timestamp": 1000.0 + i})
    memory.set_question("quiz?", ["a", "b"])
    ctx = memory.get_context()
    assert ctx["current_question"] == ("quiz?", ["a", "b"])
    assert len(ctx["verbatim"]) == 15


def _topic_change_does_not_mix_old_question(memory):
    """Смена темы: старый вопрос викторины не подмешивается в новый контекст."""
    memory.set_question("old?", ["x"])
    memory.add_utterance({"text": "new topic", "timestamp": 2000.0})
    memory.next_question_clears()
    ctx = memory.get_context()
    assert ctx["current_question"] is None
    assert "old?" not in " ".join(u.get("text", "") for u in ctx["verbatim"])


@pytest.fixture
def memory():
    from echo_sync.conversation_memory import ConversationMemory
    return ConversationMemory()


def test_a_question_after_20_turns_and_quiz(memory, no_lead):
    _twenty_turns_and_quiz(memory)


def test_topic_change_does_not_mix_old_question(memory, no_lead):
    _topic_change_does_not_mix_old_question(memory)
