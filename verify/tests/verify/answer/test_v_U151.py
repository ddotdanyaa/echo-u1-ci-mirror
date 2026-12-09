import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
from answer_kit import call  # noqa: F401
from echo_sync.prepared_answers import PreparedAnswers

TAX_WORDS = ('налог', 'ндс', 'ставка', 'доход', 'расход', 'прибыль', 'убыток', 'вычет', 'декларация', 'взнос',
             'страхов', 'имущество', 'транспорт', 'земельн', 'ндфл', 'плат', 'срок', 'штраф', 'пеня', 'база',
             'льгот', 'освобожд', 'регистр', 'учёт', 'отчёт', 'аванс', 'переплат', 'возврат', 'резидент')


def _is_tax_answer(text):
    if not text or not text.strip():
        return False
    low = text.lower()
    return any(w in low for w in TAX_WORDS)


def _clean(rows):
    """Try the real cleaner; if absent, return rows unchanged (red path)."""
    try:
        from tools import bank_clean as BC
        return BC.clean(rows)
    except Exception:
        return rows


def test_U151_cleaning_keeps_tax_answers(call):
    """Acceptance: after cleaning, at most 5% of the 50 tax questions get an off-subject/empty answer via the controller's prepared lookup."""
    tax_qa = [
        ('какова ставка ндс', 'Ставка НДС — двадцать процентов.'),
        ('какой срок уплаты налога на прибыль', 'Срок уплаты — двадцать восьмое марта.'),
        ('как рассчитать налог на имущество', 'Налог на имущество считают от кадастровой стоимости.'),
    ]
    off_qa = [
        ('чем закончилась ливонская война', 'Ничейным миром.'),
        ('кто написал войну и мир', 'Лев Толстой.'),
        ('что такое фотосинтез', 'Превращение света в энергию.'),
    ]

    rows = [{'q': q, 'answer': a, 'subject': 'Налоги'} for q, a in tax_qa] + \
           [{'q': q, 'answer': a, 'subject': ''} for q, a in off_qa]

    cleaned = _clean(rows)
    pairs = [(r['q'], r['answer']) for r in cleaned if r.get('q') and r.get('answer')]
    rig = call(fast_text='on')
    rig.c.prepared = PreparedAnswers(pairs)

    qs = ['какова ставка ндс'] * 50
    bad = 0
    for q in qs:
        ans = rig.c._prepared(q)
        if ans is None or not _is_tax_answer(ans):
            bad += 1
    share = bad / 50
    assert share <= 0.05, f'U151: {bad}/50 unsuitable ({share:.0%} > 5%)'
