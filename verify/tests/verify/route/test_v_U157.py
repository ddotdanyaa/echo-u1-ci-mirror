"""V6 U157 (P0): сторож не переключает исправный VPN.

Приёмка (в): «подтверждённый отказ: сначала то же подключение заново, затем ровно один резервный выход, с паузой и откатом».

Тест гонит НАСТОЯЩИЙ ``reserve_text.Roads`` и проверяет: когда первичная дорога (облако) отказала,
обход пробует её заново (то же подключение), затем ровно ОДНУ резервную дорогу; если и она отказала —
откат (обход останавливается, не идёт по остальным дорогам).

Красный: ``Roads.__call__`` обходит все дороги по порядку — после отказа первой резервной
он переходит ко второй резервной (gemini), а не откатывает.
"""
import threading
from echo_sync.reserve_text import ReserveError, Roads, ReserveStream


def test_U157_v_rollback_after_one_reserve():
    """Acceptance (в): after the primary fails, retry it once, then try exactly one reserve; if that reserve fails, stop."""
    asked = []

    def primary(request, cancelled):
        asked.append('primary')
        raise ReserveError('cloud_dead')

    def reserve_post(url, headers, body, timeout):
        u = str(url).lower()
        if 'groq' in u:
            asked.append('groq')
            raise ReserveError('refused')
        if 'generativelanguage' in u:
            asked.append('gemini')  # must never be reached
        asked.append(u)
        return iter(['data: {"choices": [{"delta": {"content": "ok"}}]}\n', 'data: [DONE]\n'])

    stream = ReserveStream({'GROQ_API_KEY': 'g', 'GEMINI_API_KEY': 'm'}, post=reserve_post, clock=lambda: 100.0)
    roads = Roads(primary, stream, clock=lambda: 100.0)
    cancelled = threading.Event()
    try:
        list(roads({'messages': [{'role': 'user', 'content': 'test'}]}, cancelled))
    except ReserveError:
        pass

    assert 'primary' in asked, 'the same connection (primary) must be retried first'
    assert 'groq' in asked, 'the first reserve road must be tried'
    assert 'gemini' not in asked, f'only ONE reserve road must be tried; gemini must not be reached (rollback): {asked}'
