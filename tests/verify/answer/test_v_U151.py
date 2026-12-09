import pytest
from answer_kit import call

TAX_WORDS = ('налог', 'ндс', 'ставка', 'доход', 'расход', 'прибыль', 'убыток', 'вычет', 'декларация', 'взнос',
             'страхов', 'имущество', 'транспорт', 'земельн', 'ндфл', 'плат', 'срок', 'штраф', 'пеня', 'база',
             'льгот', 'освобожд', 'регистр', 'учёт', 'отчёт', 'аванс', 'переплат', 'возврат', 'резидент')

def _is_suitable(text):
    if not text or not text.strip(): return False
    return any(w in text.lower() for w in TAX_WORDS)

def _clean_bank(rows):
    try:
        from tools import bank_clean
        return bank_clean.clean(rows)
    except (ImportError, AttributeError):
        return rows

def test_U151_bank_cleaning_suitability(call):
    """Acceptance: Bank cleaning (tools/bank_clean.py) ensures <= 5% unsuitable answers on 50 tax questions."""
    # We create a bank where each tax question has two answers: one correct and one off-topic.
    # Without cleaning, PreparedAnswers.lookup returns None for ambiguous questions.
    # The cleaner should remove the off-topic ones.
    rows = []
    for i in range(50):
        q = f'что такое налог на имущество номер {i}'
        rows.append({'q': q, 'answer': 'Это налог на имущество.', 'subject': 'Налоги'})
        rows.append({'q': q, 'answer': 'Это просто какой-то текст.', 'subject': 'Налоги', 'is_bad': True})
    
    cleaned = _clean_bank(rows)
    
    rig = call(fast_text='on')
    from echo_sync.prepared_answers import PreparedAnswers
    # PreparedAnswers.lookup returns None if there are multiple answers for the same question.
    rig.c.prepared = PreparedAnswers([(r['q'], r['answer']) for r in cleaned])
    
    unsuitable = 0
    for i in range(50):
        ans = rig.c._prepared(f'что такое налог на имущество номер {i}')
        if not _is_suitable(ans):
            unsuitable += 1
            
    share = unsuitable / 50
    assert share <= 0.05, f'U151: {unsuitable}/50 answers are unsuitable ({share:.0%} > 5%)'
