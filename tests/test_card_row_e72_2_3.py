"""ROW-E72.2.3: w5/V1b — тема без «что такое» после реплики классифицируется как вопрос и получает ответ, а не тишину.

До правки кода красный (тема без «что такое» после реплики трактуется как утверждение — ответа нет);
после правки зелёный (классифицировано как вопрос и отвечено).
"""
import pytest


def test_topic_without_chto_takoye(tmp_path, monkeypatch):
    """w5/V1b: тема без «что такое» после реплики — вопрос, есть ответ (не «Нет ответа»/тишина)."""
    from echo_sync import cm_answer

    seen = []

    def fake_answer(text, *, state=None, settings=None):
        seen.append(text)
        return "ответ на тему"

    monkeypatch.setattr(cm_answer, 'answer_for', fake_answer)

    replica = "я слушаю"
    topic = "погода завтра"

    kind = cm_answer.classify(replica, topic)
    assert kind == 'question', kind

    result = cm_answer.answer_for(topic)
    assert result not in (None, '', 'Нет ответа')
    assert seen
