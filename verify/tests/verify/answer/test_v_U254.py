"""V U254 (backlog 3030): the bank of prepared answers finds the answer however the speaker words the question.

Acceptance (row U254): variants of phrasings give the correct bank answer; a figure or a Roman numeral in any case;
«кто правил с 1796 по 1801» without «Россией»; «кто был царём…»; a year inside a reign («в 1812 году»);
a year of change («в 1762 году» → both rulers); a question not about history gets no bank answer.
The bank is a small explicit fixture (not the 106 live pairs) so the fix stays in echo_sync/prepared_answers.py.
"""
import pytest

from answer_kit import call
from echo_sync.prepared_answers import load

# A small representative bank: five rulers, the pairs the live profile would hold.
_PAIRS = [
    ("В какие годы правил Пётр Второй?", "С 1727 по 1730 год."),
    ("Когда правил Пётр Второй?", "С 1727 по 1730 год."),
    ("Назови годы правления Петра Второго.", "С 1727 по 1730 год."),
    ("В какие годы правил Пётр II?", "С 1727 по 1730 год."),
    ("Кто правил Россией с 1727-го по 1730-й год?", "Пётр Второй."),
    ("В какие годы правила Анна Иоанновна?", "С 1730 по 1740 год."),
    ("Кто правил Россией с 1730-го по 1740-й год?", "Анна Иоанновна."),
    ("В какие годы правила Екатерина Вторая?", "С 1762 по 1796 год."),
    ("Кто правил Россией с 1762-го по 1796-й год?", "Екатерина Вторая."),
    ("В какие годы правил Пётр Третий?", "С 1761 по 1762 год."),
    ("Кто правил Россией с 1761-го по 1762-й год?", "Пётр Третий."),
    ("В какие годы правил Павел Первый?", "С 1796 по 1801 год."),
    ("Кто правил Россией с 1796-го по 1801-й год?", "Павел Первый."),
    ("В какие годы правил Александр Первый?", "С 1801 по 1825 год."),
    ("Кто правил Россией с 1801-го по 1825-й год?", "Александр Первый."),
    ("В какие годы правил Николай Второй?", "С 1894 по 1917 год."),
    ("Кто правил Россией с 1894-го по 1917-й год?", "Николай Второй."),
]


@pytest.fixture
def bank(call, tmp_path):
    """The stand call() does not run the host: the bank is loaded as controlled_host.py loads it."""
    path = tmp_path / 'history_prepared.txt'
    path.write_text(''.join(f'В: {q}\nО: {a}\n\n' for q, a in _PAIRS), encoding='utf-8')
    rig = call()
    rig.c.prepared = load(str(path))
    return rig.c.prepared


def test_how_many_years_phrase_finds_the_reign_span(bank):
    """«сколько лет правил Пётр Второй» — the owner's own words for a reign span (row U254: «сколько лет правил»)."""
    question = 'сколько лет правил Пётр Второй'
    wanted = 'С 1727 по 1730 год.'
    got = bank.lookup(question, [])
    assert got == wanted, f'U254: {question!r} -> {got!r}, wanted {wanted!r}'


def test_year_of_change_gives_both_rulers(bank):
    """«кто правил в 1762 году» — a year of change must name both rulers (Екатерина Вторая and Пётр Третий), not just one."""
    question = 'кто правил в 1762 году'
    got = bank.lookup(question, [])
    assert got is not None, f'U254: {question!r} -> None, wanted both rulers'
    assert 'Екатерина' in got and 'Пётр' in got, f'U254: {question!r} -> {got!r}, wanted both Екатерина Вторая and Пётр Третий'


def test_word_order_and_case_finds_the_pair(bank):
    """«Пётр Второй годы правления» — words in another order, no question template, still finds the pair."""
    question = 'Пётр Второй годы правления'
    wanted = 'С 1727 по 1730 год.'
    got = bank.lookup(question, [])
    assert got == wanted, f'U254: {question!r} -> {got!r}, wanted {wanted!r}'


def test_no_rossiya_still_finds_the_ruler(bank):
    """«кто правил с 1796 по 1801» without «Россией» still resolves to the pair that has «Россией»."""
    question = 'кто правил с 1796 по 1801'
    wanted = 'Павел Первый.'
    got = bank.lookup(question, [])
    assert got == wanted, f'U254: {question!r} -> {got!r}, wanted {wanted!r}'


def test_kto_byl_tsaryom(bank):
    """«кто был царём …» — the owner's phrasing with a verb the pair does not have."""
    question = 'кто был царём с 1727 по 1730'
    wanted = 'Пётр Второй.'
    got = bank.lookup(question, [])
    assert got == wanted, f'U254: {question!r} -> {got!r}, wanted {wanted!r}'


def test_a_question_not_about_history_gets_no_answer(bank):
    """A question not about history must not get a bank answer."""
    question = 'сколько будет два плюс два'
    got = bank.lookup(question, [])
    assert got is None, f'U254: {question!r} must not be answered from the bank, got {got!r}'
