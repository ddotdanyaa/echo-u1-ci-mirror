"""V6 U157 (P0): сторож не переключает исправный VPN — 45 переключений исправного выхода при сбое верхнего канала.

Приёмка: «Готово, когда: (в) подтверждённый отказ: сначала то же подключение заново, затем ровно один резервный выход,
с паузой и откатом». (а)(б)(г) подтверждены замером; (в) «то же подключение заново, затем один резерв» в коде нет —
нужен шаг и тест.

Тест гонит НАСТОЯЩИЙ ``reserve_text.Roads`` — те самые дороги, по которым ходит резервный текст канала fast_text,
когда облако умерло и _roads_open() говорит «есть дороги», — и проверяет поведение из приёмки: когда основная дорога
(облако) отказала, обход пробует основную заново (то же подключение), затем ровно ОДНУ резервную дорогу; если и она
отказала — откат (обход останавливается, не идёт по остальным дорогам). Не 45 переключений, не все дороги подряд.

Красный на текущем коде: ``Roads.__call__`` обходит все дороги по порядку — после отказа первой резервной
он переходит ко второй резервной, а не откатывает. Тест падает на assert поведения: вторая резервная дорога
(gemini) не должна была быть спрошена.
"""
import threading

from echo_sync.reserve_text import ReserveError, Roads, ReserveStream

RESERVE_ANSWER = 'Ответ с резервной дороги.'


def test_after_the_primary_fails_exactly_one_reserve_is_tried_then_rollback():
    """Acceptance (в): «сначала то же подключение заново, затем ровно один резервный выход, с паузой и откатом».
    The primary (the cloud) fails — the walk retries it (the same connection). The first reserve road then fails.
    The walk must STOP there: exactly one reserve was tried, the second reserve (gemini) must never be asked (rollback).
    RED: ``Roads.__call__`` walks every road in order, so the second reserve IS asked and the assertion fails."""
    asked_roads = []

    def primary(request, cancelled):
        asked_roads.append('primary')
        raise ReserveError('cloud_dead')

    def reserve_post(url, headers, body, timeout):
        if 'groq' in str(url).lower():
            asked_roads.append('groq')
            raise ReserveError('refused')       # the first reserve road refuses
        if 'generativelanguage' in str(url).lower():
            asked_roads.append('gemini')        # the second reserve road — must never be reached
        asked_roads.append(url)
        return iter(['data: ' + '{"choices": [{"delta": {"content": "' + RESERVE_ANSWER + '"}}]}' + '\n', 'data: [DONE]\n'])

    stream = ReserveStream({'GROQ_API_KEY': 'g', 'GEMINI_API_KEY': 'm'}, post=reserve_post, clock=lambda: 100.0)
    roads = Roads(primary, stream, clock=lambda: 100.0)
    cancelled = threading.Event()

    try:
        got = list(roads({'messages': [{'role': 'user', 'content': 'test'}]}, cancelled))
    except ReserveError:
        got = []

    # the primary was tried (the same connection retry)
    assert 'primary' in asked_roads, 'the same connection (primary) must be retried first'
    # the first reserve road was tried
    assert 'groq' in asked_roads, 'the first reserve road must be tried after the primary fails'
    # the second reserve road (gemini) must NOT have been asked — exactly one reserve, then rollback
    assert 'gemini' not in asked_roads, (
        f'only ONE reserve road must be tried; the second reserve (gemini) must not be reached (rollback): {asked_roads}'
    )
