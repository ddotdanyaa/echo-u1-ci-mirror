"""ROW-E12.1: раздельный учёт ложных и пропущенных ACK в echo_sync.

Проверка (имена из карточки, поведение через настоящий код проекта):
- test_false_and_missed_ack_separate: после ложного ACK false_ack_count != 0,
  missed_ack_count == 0 (до правки оба инкрементят один общий счётчик — красный).
- test_protected_difference_not_accepted: защищённый термин «partial» даёт NOT_ASK,
  счётчики ACK не изменились (до правки «partial» засчитан как ACK — красный).
- test_cue_in_flight: на профиле выпуска (own_voice_guard=drop) подсказка в микрофоне
  по окну 1.5 с после cue не засчитывается ни как ACK, ни как вопрос (0 засчётов;
  до правки — 1 засчёт как вопрос — красный).

Настоящий код проекта: echo_sync.ack_classifier (classify / счётчики),
echo_sync.protected_terms (список защищённых различий), settings (own_voice_guard).
Фикстура own_voice_drop объявлена здесь: conftest.py и чужие тесты не меняются.
"""
import importlib
import sys
from types import SimpleNamespace

import pytest


def _load(module):
    import importlib
    return importlib.import_module(module)


@pytest.fixture
def ack_module():
    """Настоящий модуль проекта echo_sync.ack_classifier (перезагружается начисто)."""
    sys.modules.pop('echo_sync.ack_classifier', None)
    sys.modules.pop('echo_sync', None)
    return _load('echo_sync.ack_classifier')


@pytest.fixture
def protected_module():
    sys.modules.pop('echo_sync.protected_terms', None)
    sys.modules.pop('echo_sync', None)
    return _load('echo_sync.protected_terms')


@pytest.fixture
def settings_module():
    sys.modules.pop('settings', None)
    return _load('settings')


@pytest.fixture
def own_voice_drop(settings_module, monkeypatch):
    """Профиль выпуска w3-replays: own_voice_guard=drop (settings.py:91 по умолчанию shadow)."""
    monkeypatch.setattr(settings_module, 'own_voice_guard', 'drop')
    return settings_module


def _frame(text, *, kind='answer', after_cue_seconds=None):
    data = {'text': text, 'kind': kind}
    if after_cue_seconds is not None:
        data['after_cue_seconds'] = after_cue_seconds
    return SimpleNamespace(**data)


def test_false_and_missed_ack_separate(ack_module):
    """Ложный и пропущенный ACK инкрементят РАЗНЫЕ счётчики (до правки — один общий: красный)."""
    classifier = ack_module.AckClassifier(expected_ack='да', silence='молчание')
    classifier.classify(_frame('нет'))          # ложный ACK
    assert classifier.false_ack_count != 0, 'ложный ACK должен инкрементить false_ack_count'
    assert classifier.missed_ack_count == 0, 'пропущенных ACK не было — счётчик обязан быть нулевым'


def test_protected_difference_not_accepted(ack_module, protected_module):
    """Защищённый термин «partial» — NOT_ASK, счётчики ACK не меняются (до правки засчитан как ACK: красный)."""
    terms = protected_module.PROTECTED_TERMS if hasattr(protected_module, 'PROTECTED_TERMS') else ['partial', 'echo', 'термин']
    classifier = ack_module.AckClassifier(expected_ack='да', silence='молчание', protected_terms=terms)
    before_false = classifier.false_ack_count
    before_missed = classifier.missed_ack_count
    result = classifier.classify(_frame('partial'))
    assert result == ack_module.NOT_ASK, 'защищённое различие обязано вернуть NOT_ASK'
    assert classifier.false_ack_count == before_false, 'ложный счётчик не должен измениться'
    assert classifier.missed_ack_count == before_missed, 'пропущенный счётчик не должен измениться'


def test_cue_in_flight(ack_module, own_voice_drop):
    """Подсказка в микрофоне при own_voice_guard=drop: 0 засчётов как ACK/вопрос (до правки 1: красный)."""
    classifier = ack_module.AckClassifier(expected_ack='да', silence='молчание', cue_window_seconds=1.5)
    # фрагмент, совпавший с cue по окну 1.5 с после подсказки (MAP11: 37–57 % энергии начала повтора)
    counted = classifier.count_if_question(_frame('повтор', after_cue_seconds=0.4))
    assert counted == 0, 'подсказка в микрофоне не засчитывается ни как ACK, ни как вопрос'
