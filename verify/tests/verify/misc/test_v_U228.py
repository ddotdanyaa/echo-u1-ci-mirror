"""V U228 (backlog row 1885): до двадцати независимых пакетов исправлений по первопричинам
падений первого полного прогона; один сбой — один владелец; общий новый SHA.

Приёмка: «PR 72 под свою фикстуру изменил _TOKEN в echo_sync/diagnostics.py — откатить;
тесты PR 80 и 72 проверяют сами себя; таблицы причин нет — новая».

Не сделано (research): _TOKEN в echo_sync/diagnostics.py:156 НЕ откачено — пробел в символьном
классе (``[a-z0-9_ ]{1,40}``) позволяет многословному свободному тексту проходить как
«фиксированный токен», тогда как контракт reason_of — «never free text»: многословная строка
должна возвращаться как 'unknown'. Тест гонит настоящую reason_of из echo_sync.diagnostics
(используется в diagnostics.py при классификации ошибок звонка) и проверяет ПОВЕДЕНИЕ из
приёмки: свободный текст — не токен, причина — тип исключения или фиксированный токен.

Красный на текущем коде: reason_of('hello world') возвращает 'hello world' (пробел в _TOKEN
матчит свободный текст), а должен 'unknown'. Падает на assert поведения.
"""
import pytest

from echo_sync.diagnostics import _TOKEN, reason_of


# Свободный текст из нескольких слов — то, что контракт «never free text» запрещает как токен.
FREE_TEXTS = ['hello world', 'free text here', 'a b c d e', 'word word word']

# Настоящие фиксированные токены (нижний регистр, цифры, подчёркивание, без пробелов).
VALID_TOKENS = ['no_sources', 'http_429', 'timeout', 'controlled_answer_timeout', 'a', 'x' * 40]


def test_TOKEN_does_not_match_free_text():
    """Приёмка: _TOKEN (откат) не матчит многословный свободный текст — поведение regex, не текст исходника."""
    for text in FREE_TEXTS:
        assert not _TOKEN.fullmatch(text), f'_TOKEN matches free text: {text!r}'


def test_reason_of_returns_unknown_for_free_text():
    """Приёмка: reason_of возвращает 'unknown' для многословного свободного текста (не токен)."""
    for text in FREE_TEXTS:
        got = reason_of(text)
        assert got == 'unknown', f'reason_of({text!r}) returned {got!r}, expected "unknown" (free text must not be a token)'


def test_reason_of_still_accepts_single_fixed_tokens():
    """Регрессия: настоящие фиксированные токены (без пробелов) по-прежнему проходят."""
    for token in VALID_TOKENS:
        got = reason_of(token)
        assert got == token, f'reason_of({token!r}) returned {got!r}, expected the token itself'


def test_reason_of_exception_type_is_its_class_name():
    """Регрессия: исключение возвращается как имя класса (не свободный текст сообщения)."""
    assert reason_of(ValueError('the private question and a token')) == 'ValueError'
    assert reason_of(TimeoutError()) == 'TimeoutError'


def test_reason_of_none_is_unspecified():
    """Регрессия: None возвращает 'unspecified'."""
    assert reason_of(None) == 'unspecified'
