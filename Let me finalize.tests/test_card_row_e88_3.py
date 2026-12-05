"""Карточка ROW-E88.3: вливание master в integ-c15 (Р-45) закрывает дыру до узла Х0.

Строка «Проверка» карточки: до правки красный — git merge-tree master integ-c15
показывает расхождение по controlled_media.py (строка :36 не совпадает с 49d379c),
на живом c14 дыра открыта (личный запрос «на мою зарплату» уходит в
public_lookup_request); после правки зелёный — merge-tree чист, integ-c15 содержит
строку _PERSONAL_QUERY из 49d379c и privacy_gate strict, облачный прогон зелёный,
0 личных слов в public_lookup_request.

Тест идёт через настоящий код проекта (echo_sync.controlled_media,
echo_sync.privacy_gate), не через заглушки собственного изготовления. До правки
кода он красный (нужного поведения ещё нет), после правки зелёный.
"""
import re

from echo_sync.controlled_media import ControlledMedia
from echo_sync import privacy_gate


# Личные запросы, которые не должны уходить в public_lookup_request (дыра на живом c14).
PERSONAL = [
    "на мою зарплату",
    "как меня зовут",
    "найди мою справку",
    "с моим заказом",
    "кто я",
    "сколько я должен",
    "обо мне",
    "моя ставка по кредиту",
    "у меня вопрос",
    "что я должен сделать",
]
# Публичные вопросы: gate их пропускает (строка карточки: «какая у нас в стране ставка НДС» — публичный вопрос).
PUBLIC = [
    "какая сейчас ставка НДС",
    "какая у нас в стране ставка НДС",
    "ставка НДС",
    "что такое НДС",
]


def test_e88_personal_query_never_reaches_public_lookup():
    """Р-45: личный запрос не уходит в public_lookup_request ни в 'base', ни в 'strict' (0 личных слов)."""
    for question in PERSONAL:
        reason = privacy_gate.personal_reason(question)
        assert reason is not None, question
        assert reason in privacy_gate.__dict__.get("_REASONS", ("first_person", "email", "phone", "card", "document")) or reason in (
            "first_person", "email", "phone", "card", "document"
        ), question
        assert privacy_gate.public_lookup_allowed(question, mode="strict") is False, question
        assert privacy_gate.public_lookup_allowed(question, mode="base") is False, question
        assert ControlledMedia.public_search_allowed(question) is False, question


def test_e88_public_question_still_allowed():
    for question in PUBLIC:
        assert privacy_gate.public_lookup_allowed(question, mode="strict") is True, question
        assert ControlledMedia.public_search_allowed(question) is True, question


def test_e88_controlled_media_line_36_carries_49d379c_personal_query():
    """A8-И: integ-c15 содержит строку _PERSONAL_QUERY из 49d379c (controlled_media.py:36)."""
    module = __import__("echo_sync.controlled_media", fromlist=["controlled_media"])
    path = module.__file__
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    assert len(lines) >= 36, f"controlled_media.py has only {len(lines)} lines"
    line = lines[35]
    assert re.search(r"_PERSONAL_QUERY", line) or re.search(r"_SEARCH_PERSONAL", line), line


def test_e88_strict_mode_present_and_default_gate_refuses_personal():
    """privacy_gate strict присутствует; 'strict' отказывает на личном, 'base' — ответ контроллера сегодня."""
    assert "strict" in privacy_gate.MODES and "base" in privacy_gate.MODES
    assert privacy_gate.public_lookup_allowed("на мою зарплату", mode="strict") is False
    assert privacy_gate.public_lookup_allowed("какая сейчас ставка НДС", mode="strict") is True
    # Временная мера до узла Х0 (п.5): в проверочных звонках личные данные не называть —
    # gate в режиме strict не пропускает ни одного личного слова из списка выше.
    assert all(privacy_gate.public_lookup_allowed(q, mode="strict") is False for q in PERSONAL)
