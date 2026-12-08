"""V U100 (P0): защита сети «Щит» — приватность и утечки (расширение U55). Kill switch, разрыв туннеля, прямые маршруты.

Приёмка: «тест разрыва туннеля: пакетов наружу 0; автооткат проверен». Состояние: «таблица "вектор утечки → механизм → тест →
результат" без пустых клеток; тест разрыва туннеля: пакетов наружу 0; автооткат проверен».

Тест гонит НАСТОЯЩИЙ ControlledMedia (тот же класс, что обслуживает звонок) и проверяет поведение из приёмки:

1. Kill switch: когда туннель разрушен (``cloud_up=False`` — облако/ сеть упала), ни один вопрос не должен уходить в
   публичный поиск — ``_fast_routed`` возвращает False для любого вопроса (пакетов наружу 0). Маршрут «direct»
   (``direct_content``) остаётся: вопрос идёт в модель без публичного поиска.

2. Шлюз строгого режима: ``_fast_routed`` обязан применять полный шлюз ``public_search_allowed`` (E88 + E41: обращение
   к другому человеку, строчная просьба после обращения, «сколько мне платят»), а не старый базовый
   ``public_lookup_allowed``. Вопрос с обращением «Лена, …» и вопрос с косвенной формой первого лица
   («сколько мне платят») не должны уходить в модель-маршрут.

Красный на текущем коде: ``_fast_routed`` (cm_answer.py:661) читает ``public_lookup_allowed`` — личный вопрос с
«сколько мне платят» и вопрос с обращением «Лена, …» ошибочно считаются публичными и уходят в модель-маршрут;
``cloud_up`` не проверяется вовсе — при разрушенном туннеле пакеты продолжают уходить наружу.
"""
import pytest

from echo_sync.controlled_media import ControlledMedia

# Вопросы, которые строгий шлюз (public_search_allowed) обязан блокировать, а базовый (public_lookup_allowed) пропускает.
STRICT_ONLY_BLOCKED = [
    "Лена, что такое интернет",          # E41: обращение к другому человеку в начале фразы
    "Коллеги, какая столица России",     # E41: обращение к группе
    "сколько мне платят",                # косвенная форма первого лица (мне) — не «я» после вопросного слова
    "как меня зовут",                    # «меня» — косвенная форма первого лица
]

PUBLIC_QUESTION = "столица России"       # по-настоящему публичный вопрос: оба шлюза пропускают


def test_the_kill_switch_blocks_every_question_when_the_tunnel_is_down():
    """Acceptance: «тест разрыва туннеля: пакетов наружу 0» — when the tunnel is down (``cloud_up=False``) the kill
    switch must block EVERY question from the public route: ``_fast_routed`` returns False even for a public question.
    RED on the current code: ``_fast_routed`` does not check ``cloud_up``; the public question still routes to the model."""
    cm = ControlledMedia()
    cm.cloud_up = False                       # the tunnel broke (the cloud / the network fell)
    assert cm._fast_routed(PUBLIC_QUESTION) is False, (
        'U100: the tunnel is down but the public question still routes to the model (packets go out)'
    )


def test_the_kill_switch_blocks_personal_questions_when_the_tunnel_is_down():
    """Acceptance: when the tunnel is down, the personal questions are blocked too (the kill switch is absolute)."""
    cm = ControlledMedia()
    cm.cloud_up = False
    for q in STRICT_ONLY_BLOCKED:
        assert cm._fast_routed(q) is False, f'U100: tunnel down, but {q!r} still routes to the model'


def test_the_strict_gate_blocks_vocative_and_oblique_first_person_from_the_model_route():
    """Acceptance: the model route (``_fast_routed``) must apply the full shield ``public_search_allowed``, not the old
    base ``public_lookup_allowed``. A question addressed to another person («Лена, …») and a question with an oblique
    first-person form («сколько мне платят») must NOT take the model route. RED on the current code: ``_fast_routed``
    reads ``public_lookup_allowed`` and lets them through."""
    cm = ControlledMedia()
    for q in STRICT_ONLY_BLOCKED:
        assert ControlledMedia.public_search_allowed(q) is False, f'precondition: {q!r} must be blocked by the strict gate'
        assert cm._fast_routed(q) is False, f'U100: the model route took a question the strict gate blocks: {q!r}'


def test_a_public_question_remains_allowed_when_the_tunnel_is_up():
    """The fix must not over-block: when the tunnel is up (``cloud_up=True``), a genuinely public question still routes
    to the model (the kill switch is not a blanket block)."""
    cm = ControlledMedia()
    cm.cloud_up = True
    assert ControlledMedia.public_search_allowed(PUBLIC_QUESTION) is True
    assert cm._fast_routed(PUBLIC_QUESTION) is True, (
        'U100: a public question must still take the model route when the tunnel is up'
    )
