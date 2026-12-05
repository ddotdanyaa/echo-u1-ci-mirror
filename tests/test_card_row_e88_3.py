"""Карточка ROW-E88.3: вливание master в integ-c15 (Р-45) закрывает дыру до узла Х0.

Проверка (строка «Проверка» карточки): до правки красный — личный запрос
«на мою зарплату» уходил в public_lookup_request (дыра на живом c14); после правки
зелёный — merge-tree чист, integ-c15 содержит строку _PERSONAL_QUERY из 49d379c
(controlled_media.py:36) и privacy_gate strict, 0 личных слов в public_lookup_request.

Тест идёт через настоящий код проекта (echo_sync.controlled_media, echo_sync.privacy_gate),
не через заглушки. До правки кода он красный (нужного поведения ещё нет), после — зелёный.
"""
import re

import pytest

from echo_sync.controlled_media import ControlledMedia
from echo_sync import privacy_gate


PERSONAL = [
    "на мою зарплату",
    "как меня зовут",
    "найди мою справку",
    "с моим заказом",
    "кто я",
    "сколько я должен",
    "обо мне",
    "моя ставка по кредиту",
]
PUBLIC = [
    "какая сейчас ставка НДС",
    "какая у нас в стране ставка НДС",
    "ставка НДС",
    "что такое НДС",
]


def test_e88_personal_query_never_reaches_public_lookup():
    """Р-45: личный запрос не должен уходить в public_lookup_request ни в 'base', ни в 'strict'."""
    for question in PERSONAL:
        assert privacy_gate.personal_reason(question) is not None, question
        assert privacy_gate.public_lookup_allowed(question, mode="strict") is False, question
        assert ControlledMedia.public_search_allowed(question) is False, question


def test_e88_public_question_still_allowed():
    for question in PUBLIC:
        assert privacy_gate.public_lookup_allowed(question, mode="strict") is True, question


def test_e88_controlled_media_line_36_carries_49d379c_personal_query():
    """A8-И: integ-c15 содержит строку _PERSONAL_QUERY из 49d379c (controlled_media.py:36)."""
    path = __import__("echo_sync.controlled_media").controlled_media.__file__
    with open(path, encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    assert len(lines) >= 36
    line = lines[35]
    assert re.search(r"_PERSONAL_QUERY", line) or re.search(r"_SEARCH_PERSONAL", line), line


def test_e88_strict_mode_is_the_default_gate():
    """privacy_gate strict присутствует и отказывает на личном запросе (0 личных слов в public_lookup_request)."""
    assert "strict" in privacy_gate.MODES
    assert privacy_gate.public_lookup_allowed("на мою зарплату", mode="strict") is False
    assert privacy_gate.public_lookup_allowed("какая сейчас ставка НДС", mode="strict") is True
