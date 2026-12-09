"""V4 U232 (P0): «поиск + память» через ControlledMedia.

В одном разговоре: сказано условие викторины (память), задан вопрос «проверь»
(поиск — публичный lookup, запись в lookup_calls мира), после двадцати чужих
реплик вопрос «А?» должен вернуть ответ викторины (память: контекст викторины
в запросе). Красный тест — карточка дефекта для поиска (fast_text / lookup)
или памяти (v6_memory / cm_answer).
"""
from memory_kit import M

QUIZ = 'Вопрос викторины: какая столица Франции? Вариант А Лондон. Вариант Б Париж. Вариант В Берлин.'
SEARCH_Q = 'Проверь, пожалуйста, что такое гидравлический удар.'


def test_search_records_lookup(tmp_path):
    """The 'проверь' question must record a public lookup in the world's lookup_calls."""
    call = M.Call(tmp_path)
    try:
        call.go(1.0)
        call.say(QUIZ)
        call.pump(10.0, 1.0)
        call.say(SEARCH_Q)
        call.pump(5.0, 1.0)
    finally:
        call.close()
    assert len(call.w.lookup_calls) > 0, 'поиск не сработал: lookup_calls пуст после вопроса «проверь»'


def test_quiz_context_survives_twenty_chatters(tmp_path):
    """After 20 foreign turns, «А?» must still see the quiz context in its request."""
    call = M.Call(tmp_path)
    try:
        call.go(1.0)
        call.say(QUIZ)
        call.pump(10.0, 1.0)
        call.say(SEARCH_Q)
        call.pump(5.0, 1.0)
        for _ in range(20):
            call.chatter()
            call.pump(12.0, 1.0)
        call.say('А?')
        call.pump(5.0, 1.0)
        try:
            request = call.request_for('А?')
        except StopIteration:
            request = None
        seen = M.whole(request) if request is not None else ''
    finally:
        call.close()
    assert request is not None, '«А?» не породил запроса'
    assert 'Вариант А Лондон' in seen, f'контекст викторины не в запросе «А?»: {seen[:400]!r}'
