"""V E58.1 (P3, last): the exchange rate of the Central Bank without the model: ``echo_sync/direct_sources.py`` (the module of the branch w4-direct is not on claude/one and not in the mirror: it is written anew
from this contract). ``warm(fetch)`` runs in the background when a call opens and keeps the data and its date in memory; ``lookup(text, now)`` reads only the memory and returns the sentence to say, or ``None``
(the question then goes the usual way). Weather is NOT in this card (the coordinator's decision of 06 Dec: it needs a table of cities and a second source; it becomes a line of its own).

The shape of the data is the CBR daily JSON (cbr-xml-daily.ru): ``{'Date': ISO, 'Valute': {'USD': {'CharCode', 'Nominal', 'Name', 'Value'}, ...}}``. Words: доллар -> USD, евро -> EUR, иен/йен -> JPY.
The sentence names the date of the DATA («на 5 декабря»), the nominal («за 100 иен» when it is not 1) and writes the number with a comma and two decimals. Not run on the laptop; no network.
"""
import datetime

import pytest

RATES = {'Date': '2026-12-05T11:30:00+03:00', 'Valute': {
    'USD': {'CharCode': 'USD', 'Nominal': 1, 'Name': 'Доллар США', 'Value': 90.5},
    'EUR': {'CharCode': 'EUR', 'Nominal': 1, 'Name': 'Евро', 'Value': 98.25},
    'JPY': {'CharCode': 'JPY', 'Nominal': 100, 'Name': 'Японских иен', 'Value': 58.1}}}
DAY = datetime.datetime(2026, 12, 5, 15, 0)


def _module():
    try:
        from echo_sync import direct_sources as module
    except ImportError:
        pytest.fail('E58.1: echo_sync/direct_sources.py does not exist')
    module.reset()
    return module


@pytest.fixture
def D():
    module = type('Lazy', (), {})()
    holder = {}

    def get(name):
        def call(*args, **kwargs):
            if 'm' not in holder:
                holder['m'] = _module()
            return getattr(holder['m'], name)(*args, **kwargs)
        return call
    for name in ('warm', 'lookup', 'reset'):
        setattr(module, name, get(name))
    yield module
    if 'm' in holder:
        holder['m'].reset()


def test_the_dollar_rate_is_said_from_memory_with_the_date_of_the_data(D):
    assert D.warm(lambda: RATES) is True
    said = D.lookup('Какой сейчас курс доллара', DAY)
    assert said and '90,50' in said and '5 декабря' in said, said
    assert '98,25' in D.lookup('курс евро', DAY)


def test_a_nominal_other_than_one_is_named(D):
    D.warm(lambda: RATES)
    said = D.lookup('Какой курс японской иены', DAY)
    assert said and '100' in said and '58,10' in said, said


@pytest.mark.parametrize('text', ['какой был курс доллара вчера', 'курс доллара на прошлой неделе', 'курс доллара меня не интересует', 'как называется столица Австралии', 'сколько будет сто на пять'])
def test_a_date_a_negation_or_another_question_is_no_direct_answer(D, text):
    D.warm(lambda: RATES)
    assert D.lookup(text, DAY) is None


def test_before_the_warm_up_and_after_the_data_went_stale_there_is_no_answer(D):
    assert D.lookup('курс доллара', DAY) is None
    D.warm(lambda: RATES)
    assert D.lookup('курс доллара', DAY + datetime.timedelta(days=7)) is None, 'data of five days ago and older is stale: the usual way answers'


def test_a_failed_fetch_leaves_the_earlier_data_and_says_so_by_false(D):
    D.warm(lambda: RATES)

    def broken():
        raise OSError('no network')
    assert D.warm(broken) is False
    assert '90,50' in D.lookup('курс доллара', DAY)
    D.reset()
    assert D.warm(broken) is False and D.lookup('курс доллара', DAY) is None
