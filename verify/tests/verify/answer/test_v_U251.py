"""V U251 (backlog 3027): English voice for English words, Russian voice for Russian words.

Row U251: in the English practice mode (U249) the English answer is read by the en-US voice (Zira) always, even a single word
(«Salary»); outside the mode a single Latin word inside a Russian phrase is still read by the Russian voice.
Owner 09.12 00:45: «не забывай про озвучку, да, чтобы английская работала».

Seen on claude/one 049477b2 (coordinator, 09.12): lang_ssml('Salary') -> Zira (right), but lang_ssml('Зарплата — salary.') and
lang_ssml('Ваша salary.') put the Russian word into the Zira element too, so Zira reads «Зарплата». PR 838 (ROW-U251.v1) did the
opposite of the row - it turned the lone 'Salary' Russian - and was closed.
"""
import re

import pytest

from echo_sync.sapi_worker import lang_ssml

EN_ELEMENT = re.compile(r'<voice[^>]*xml:lang="en-US"[^>]*>(.*?)</voice>', re.S)
CYRILLIC = re.compile(r'[А-Яа-яЁё]')


def english_parts(text):
    ssml = lang_ssml(text)
    return [] if ssml is None else EN_ELEMENT.findall(ssml)


@pytest.mark.parametrize('answer', ['Salary', 'Salary.', 'Big dream'])
def test_the_english_answer_of_the_mode_is_read_by_the_english_voice(answer):
    parts = english_parts(answer)
    assert parts and answer.rstrip('.') in ' '.join(parts), f'U251: {answer!r} is not in an en-US voice element: {lang_ssml(answer)!r}'


@pytest.mark.parametrize('text', ['Зарплата — salary.', 'Ваша salary.', 'Salary — это зарплата.', 'Скажи: big dream, понимаешь?'])
def test_a_russian_word_is_never_read_by_the_english_voice(text):
    for part in english_parts(text):
        assert not CYRILLIC.search(part), f'U251: the English voice would read Russian words {part!r} in {lang_ssml(text)!r}'


def test_a_single_latin_word_in_a_russian_phrase_stays_russian():
    assert lang_ssml('Ссылка в Excel.') is None
