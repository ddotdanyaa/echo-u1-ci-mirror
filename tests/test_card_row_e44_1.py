"""ROW-E44.1: bidirectional adjacent-phrases table for dispute/doubt intents reaching job.

Red before the table rows are added (lookup returns None/'—'), green after.
"""
import pytest


DISPUTE_YEAR = 'Нет, год вы назвали неверный'
DOUBT_ARE_YOU_SURE = '<порция>, ты уверена'


@pytest.fixture
def adjacent_table():
    """The phrase-routing table the card names (echo_sync.user_intents or the closest module).

    The next code-edit step creates ``adjacent_phrases`` (or the rows on it); until then
    this import fails and the test is red.
    """
    from echo_sync.user_intents import adjacent_phrases
    return adjacent_phrases


def test_adjacent_phrases_bidirectional(adjacent_table):
    IN, OUT, JOB = 'IN', 'OUT', 'job'
    for phrase in (DISPUTE_YEAR, DOUBT_ARE_YOU_SURE):
        assert adjacent_table.lookup(IN, phrase) == JOB
        response = adjacent_table.lookup(OUT, JOB, phrase)
        assert response not in (None, '', '—')
