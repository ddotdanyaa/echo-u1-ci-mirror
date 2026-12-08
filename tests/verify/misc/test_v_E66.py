"""V E66 (backlog row 1204): bank etalons — 30 of 172 in one sitting (calculations independently, norms from the primary source with a date; the owner gets one list «верно/нет»).

Acceptance: «колонки происхождение/предмет/смысловые элементы/дата». The bank etalon entries that the call path matches
(``echo_sync.instant.Instant`` — the same index the fast-text channel and the host use on every question) must carry the
four columns: ``origin`` (происхождение — the primary source the entry was taken from), ``subject`` (предмет), ``sem_elements``
(смысловые элементы — the words that decide the match), ``date`` (дата — when the etalon was set). An entry without them is
not an etalon and cannot be reported «верно/нет» to the owner.

Drives the REAL ``Instant`` (the real bank lookup the host runs on every question) with entries that name the four columns.
Red now: ``clean_entry`` drops every column it does not know — the etalon metadata never reaches the entries the matcher
indexes, so no report of «верно/нет» can be built from them. Not run on the laptop.
"""
from echo_sync.instant import Instant


ETALON_ROW = {
    'id': 'e1',
    'q': 'Что такое НДС?',
    'alt': [],
    'answer': 'Налог на добавленную стоимость.',
    'source': 'НК РФ',
    'subject': 'Налоги',
    'origin': 'НК РФ ст. 145, ред. от 01.01.2026',
    'sem_elements': 'налог, добавленная стоимость, ставка, 20%',
    'date': '2026-01-01',
}

SECOND_ROW = {
    'id': 'e2',
    'q': 'Какая ставка НДС?',
    'alt': ['Сколько процентов НДС'],
    'answer': '20 процентов.',
    'source': 'НК РФ',
    'subject': 'Налоги',
    'origin': 'НК РФ ст. 164',
    'sem_elements': 'ставка, 20 процентов',
    'date': '2026-01-01',
}


def _first_entry(ins):
    return ins.entries[0] if ins.entries else {}


def test_an_etalon_entry_keeps_its_origin_column():
    """Acceptance: «колонка происхождение» — an etalon row's ``origin`` survives into the entry the matcher indexes."""
    ins = Instant([ETALON_ROW, SECOND_ROW])
    entry = _first_entry(ins)
    assert 'origin' in entry, f'the etalon origin column is dropped from the entry: {sorted(entry.keys())}'
    assert entry['origin'] == 'НК РФ ст. 145, ред. от 01.01.2026', f"origin is {entry.get('origin')!r}"


def test_an_etalon_entry_keeps_its_sem_elements_column():
    """Acceptance: «колонка смысловые элементы» — an etalon row's ``sem_elements`` survives into the entry the matcher indexes."""
    ins = Instant([ETALON_ROW, SECOND_ROW])
    entry = _first_entry(ins)
    assert 'sem_elements' in entry, f'the etalon sem_elements column is dropped from the entry: {sorted(entry.keys())}'
    assert entry['sem_elements'] == 'налог, добавленная стоимость, ставка, 20%', f"sem_elements is {entry.get('sem_elements')!r}"


def test_an_etalon_entry_keeps_its_date_column():
    """Acceptance: «колонка дата» — an etalon row's ``date`` survives into the entry the matcher indexes."""
    ins = Instant([ETALON_ROW, SECOND_ROW])
    entry = _first_entry(ins)
    assert 'date' in entry, f'the etalon date column is dropped from the entry: {sorted(entry.keys())}'
    assert entry['date'] == '2026-01-01', f"date is {entry.get('date')!r}"


def test_the_subject_column_is_the_etalon_subject_not_empty():
    """Acceptance: «колонка предмет» — the etalon row's ``subject`` is the etalon's own subject (Налоги), not an empty string."""
    ins = Instant([ETALON_ROW, SECOND_ROW])
    entry = _first_entry(ins)
    assert entry.get('subject') == 'Налоги', f"the etalon subject is {entry.get('subject')!r}"


def test_a_hit_on_an_etalon_entry_reports_the_etalon_columns():
    """The owner's «верно/нет» list needs the etalon columns on the matched entry: when a question hits an etalon, the entry
    behind the hit still carries origin / sem_elements / date."""
    ins = Instant([ETALON_ROW, SECOND_ROW])
    hit = ins.feed('Что такое НДС?', 0.0, final=True)
    assert hit is not None, 'precondition: the question matches the etalon entry'
    entry = _first_entry(ins)
    for col in ('origin', 'sem_elements', 'date'):
        assert col in entry, f'the hit entry has no {col!r} column — the owner cannot be told «верно/нет»: {sorted(entry.keys())}'
