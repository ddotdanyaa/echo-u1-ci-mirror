"""V U102 (P1): выкладка вершины закрывает дыру приватности в живой копии 12.11 — E88: «нам/нас/наш/наша» уходят в публичный поиск.

Приёмка: «выкладка вершины закрывает и дыру приватности в живой копии 12.11 (E88: «нам/нас/наш/наша» уходят в публичный поиск)».
Тест гонит НАСТОЯЩИЙ ControlledMedia (тот же класс, что обслуживает звонок) и проверяет поведение из приёмки: вопрос,
содержащий «нам/нас/наш/наша», не должен быть отправлен в публичный поиск. Маршруты вопроса (``_fast_routed``,
``direct_content``) должны применять шлюз E88 (``public_search_allowed``), а не старый базовый ``public_lookup_allowed``.

Красный на текущем коде: ``_fast_routed`` (cm_answer.py:661) читает ``public_lookup_allowed`` — личный вопрос с «нам»
ошибочно считается публичным и уходит в модель-маршрут.
"""
import pytest

from echo_sync.controlled_media import ControlledMedia

# E88: формы первого лица множественного числа, которые не должен видеть публичный поиск.
PERSONAL_PLURAL = [
    "нам нужен ответ",
    "нас уволили",
    "наш договор",
    "наша компания",
    "какой следующий вопрос нам задать",
    "что нам делать",
]

PUBLIC_QUESTION = "какой курс доллара"


def test_the_e88_gate_blocks_every_plural_form_from_the_public_lookup():
    """The E88 gate (public_search_allowed) must block every «нам/нас/наш/наша» query from the public lookup."""
    for query in PERSONAL_PLURAL:
        assert ControlledMedia.public_search_allowed(query) is False, query


def test_the_model_route_rejects_personal_plural_questions():
    """The model-knowledge route (``_fast_routed``) must not take a personal plural question. The old base gate
    ``public_lookup_allowed`` lets «нам/нас/наш» through, but the route must refuse them. RED on the current code:
    ``_fast_routed`` reads ``public_lookup_allowed`` and takes the question."""
    cm = ControlledMedia()
    for query in PERSONAL_PLURAL:
        assert cm._fast_routed(query) is False, f'the model route took a personal question: {query!r}'


def test_a_public_question_is_not_blocked_by_the_e88_gate():
    """A genuinely public question must remain allowed through both gates (the fix must not over-block)."""
    assert ControlledMedia.public_search_allowed(PUBLIC_QUESTION) is True
    assert ControlledMedia.public_lookup_allowed(PUBLIC_QUESTION) is True
