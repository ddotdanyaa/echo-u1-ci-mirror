"""Карточка ROW-E34.1: fallback text and job requirement validation for cloud answers.

Проверка: ``pytest tests/verify/answer/test_v_E34.py::test_fallback_rejection_rules`` -
не-yes/no вопрос о годе без валидного job до правки возвращает голое «Да.», после правки -
валидный поиск/fallback (правило H6.1 / правило 3 «Не нашёл»).
"""
import pytest

from echo_sync import engine as engine_module
from engine_say import engine_reply


def test_fallback_rejection_rules(tmp_path, monkeypatch, no_lead):
    """Не-yes/no вопрос (год) без валидного job: голое «Да.» отвергается, идёт fallback «Не нашёл»."""
    def bare_yes(question, history, context, request, model):
        return 'Да.'

    engine = engine_module.EchoEngine(tmp_path / 'e34.sqlite3', bare_yes)
    answer = engine_reply(engine, session_id='e34', turn_id='q1', text='Какой сейчас год?')
    assert answer != 'Да.', 'bare "Да." must be rejected for a non-yes/no year question'
    assert 'Не нашёл' in answer, f'expected rule-3 fallback, got {answer!r}'
