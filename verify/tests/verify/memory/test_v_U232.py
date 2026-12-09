"""V4 U232 (P0): «поиск + память» через ControlledMedia.

В одном разговоре: сказано условие викторины (память), задан вопрос «проверь»
(поиск — публичный lookup, запись в lookup_calls мира), после двадцати чужих
реплик вопрос «А?» должен вернуть ответ викторины (память: контекст викторины
в запросе). Красный тест — карточка дефекта для поиска (fast_text / lookup)
или памяти (v6_memory / cm_answer).
"""
import re

from memory_kit import M, request_asking, say_raw

QUIZ = 'Вопрос викторины: какая столица Франции? Вариант А Лондон. Вариант Б Париж. Вариант В Берлин.'
SEARCH_Q = 'Проверь, пожалуйста, что такое гидравлический удар.'


def mind(request):
    q = M.asked(request).strip()
    if q == 'А?':
        found = re.findall(r'Вариант А ([А-Яа-я]+)', M.whole(request))
        return ('Вариант А — %s.' % '; '.join(dict.fromkeys(found))) if found else M.UNKNOWN
    if q == SEARCH_Q:
        return 'Гидравлический удар — это скачок давления в трубе.' if 'гидравлический удар' in M.whole(request).lower() else M.UNKNOWN
    return '—'


def test_search_question_records_a_lookup(tmp_path):
    call = M.Call(tmp_path, mind=mind)
    try:
        call.go(1.0)
        call.say(QUIZ)
        call.pump(10.0, 1.0)
        call.say(SEARCH_Q)
        call.pump(5.0, 1.0)
        lookups = len(call.w.lookup_calls)
    finally:
        call.close()
    assert lookups > 0, f'поиск не сработал: lookup_calls пуст после вопроса «проверь» ({lookups})'


def test_quiz_context_survives_twenty_chatters_after_search(tmp_path):
    call = M.Call(tmp_path, mind=mind)
    try:
        call.go(1.0)
        call.say(QUIZ)
        call.pump(10.0, 1.0)
        call.say(SEARCH_Q)
        call.pump(5.0, 1.0)
        for _ in range(20):
            call.chatter()
            call.pump(12.0, 1.0)
        say_raw(call, 'А?', 'ua')
        call.pump(2.0, 1.0)
        request = request_asking(call, 'А?')
        cues = call.cues()
    finally:
        call.close()
    assert request is not None, f'«А?» не породил запроса'
    assert 'Вариант А Лондон' in M.whole(request), f'контекст викторины не в запросе «А?»: {M.memory_of(request)[:400]!r}'
    assert any('Вариант А — Лондон.' in cue for cue in cues), f'ответ «А?» не использовал память викторины: {cues[-3:]}'
