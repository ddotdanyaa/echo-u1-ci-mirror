"""V4 U232 (P0): «поиск + память» через ControlledMedia. Строка бэклога: система готова к живому разговору владельца — разные вопросы, поиск, память. Приёмка: тест «поиск + память» через ControlledMedia.

Настоящий ControlledMedia через ``helpers_night_memory.Call`` (ledger на диске, v6_memory, канал fast_text): в одном разговоре сказано условие (память), задан вопрос «проверь» (поиск — публичный lookup), после двадцати чужих реплик вопрос «А?» должен вернуть ответ викторины (память: контекст викторины в запросе) и сам lookup должен был случиться (поиск: запись в ``lookup_calls`` мира). Текстовая модель отвечает из одного запроса. Не гоняется на ноутбуке. Красный тест — карточка дефекта для памяти (v6_memory / cm_answer) или поиска (fast_text / lookup).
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


def test_search_and_memory_in_one_conversation(tmp_path):
    call = M.Call(tmp_path, mind=mind)
    try:
        call.go(1.0)
        call.say(QUIZ)
        call.pump(10.0, 1.0)
        # поиск: вопрос «проверь» должен вызвать публичный lookup
        call.say(SEARCH_Q)
        call.pump(5.0, 1.0)
        lookups_before = len(call.w.lookup_calls)
        # двадцать чужих реплик между викториной и «А?»
        for _ in range(20):
            call.chatter()
            call.pump(12.0, 1.0)
        say_raw(call, 'А?', 'ua')
        request = request_asking(call, 'А?')
        cues = call.cues()
    finally:
        call.close()
    assert lookups_before > 0, f'поиск не сработал: lookup_calls пуст (вопрос «проверь» не вызвал публичного поиска)'
    assert request is not None, f'«А?» не породил запроса (последние asked: {[M.asked(r) for n, _, r in call.requests][-3:]})'
    assert 'Вариант А Лондон' in M.whole(request), f'контекст викторины не в запросе «А?»: {M.memory_of(request)[:400]!r}'
    assert any('Вариант А — Лондон.' in cue for cue in cues), f'ответ «А?» не использовал память викторины: {cues[-3:]}'
