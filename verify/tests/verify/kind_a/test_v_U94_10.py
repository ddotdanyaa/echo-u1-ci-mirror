"""V4 U94.10 (классификатор): поведение силы вопроса с учётом возраста порции."""
from echo_sync.classifier import analyze, QUESTION
import pytest

def test_U94_10_old_portion_makes_weak_question_strong():
    """Если порция ждёт ответа долго (старая), короткий вопрос должен быть сильным (QUESTION)."""
    # Текст вопроса, который сейчас классифицируется как weak/silent
    text = "почему" 
    
    # Эмулируем состояние с ждущей порцией.
    # 'issued_at': 0 (порция выдана давно).
    # Классификатор должен использовать это поле для оценки возраста.
    state = {
        'chunks': ['ответ'],
        'chunk_index': 0,
        'issued_at': 0
    }
    
    # Сейчас это возвращает silent (weak_question_ignored).
    # После реализации фичи 'почему' с порцией, ожидающей > 45с, должно стать QUESTION.
    decision = analyze(text, state, {})
    
    assert decision.kind == QUESTION, f"Ожидался сильный вопрос (QUESTION), но получили {decision.kind} (reason: {decision.reason})"
