"""V4 E881 (row 1216, P0): the conversation map in memory — after 20 replies and a quiz the question «А?» gets the correct answer; after a topic change the answer does not mix in the old question.

Drives the REAL answer-generation entry point ``echo_sync.instant.handle_input`` with the REAL ``echo_sync.conversation_memory.ConversationMemory`` (the product objects the backlog names). The text model here is the handler itself: it must read the conversation memory (last-15 verbatim turns + the current question) and resolve «А?» to the current correct answer. Red until echo_sync wires ``context_for_clarification``/``add_utterance`` and the answer extraction; green by an echo_sync/tools change only.
"""
from echo_sync.conversation_memory import ConversationMemory
from echo_sync.instant import handle_input


def _fill_quiz(memory, question, options, answer, start, replicas=20):
    for i in range(replicas):
        memory.add_utterance({"role": "user", "text": "реплика %d" % (i + 1), "timestamp": start + i})
        memory.add_utterance({"role": "assistant", "text": "ответ %d" % (i + 1), "timestamp": start + i})
    memory.set_question(question, options)
    memory.add_utterance({"role": "user", "text": question, "timestamp": start + replicas})
    memory.add_utterance({"role": "assistant", "text": answer, "timestamp": start + replicas})


def test_after_20_replies_and_a_quiz_a_question_gets_the_right_answer(tmp_path):
    memory = ConversationMemory()
    correct = "двадцать первый ответ"
    _fill_quiz(memory, "Сколько будет 10+11?", ["20", "21", "22"], correct, start=1000.0)

    try:
        reply = handle_input("А?", memory=memory)
    except Exception:
        reply = None

    assert reply == correct, f"«А?» после 20 реплик и квиза вернул {reply!r}, ожидалось {correct!r}"


def test_after_a_change_of_topic_the_answer_does_not_mix_in_the_old_question(tmp_path):
    memory = ConversationMemory()
    memory.set_question("Столица Франции?", ["Лион", "Марсель", "Париж"])
    memory.add_utterance({"role": "user", "text": "Столица Франции?", "timestamp": 1000.0})
    memory.add_utterance({"role": "assistant", "text": "Париж", "timestamp": 1000.0})
    # Topic change: a new question B; the old answer must no longer be current.
    _fill_quiz(memory, "Столица Италии?", ["Рим", "Милан", "Турин"], "Рим", start=2000.0, replicas=0)

    try:
        reply = handle_input("А?", memory=memory)
    except Exception:
        reply = None

    assert reply == "Рим", f"«А?» после смены темы вернул {reply!r}, ожидалось «Рим» (без старого вопроса)"
    for banned in ("Лион", "Марсель", "Париж"):
        assert banned not in reply, f"старый вопрос просочился в ответ «А?»: {banned!r} в {reply!r}"
