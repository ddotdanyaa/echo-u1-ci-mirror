"""U151: чистка банка готовых ответов по предметам — неподходящие ответы долой, качество важнее размера."""


def _suitable(row):
    answer = (row.get('answer') if isinstance(row, dict) else getattr(row, 'answer', None)) or ''
    if not answer or not str(answer).strip():
        return False
    if row.get('is_bad') if isinstance(row, dict) else getattr(row, 'is_bad', False):
        return False
    return True


def clean(rows):
    """Убирает из банка неподходящие ответы (is_bad, пустой ответ), оставляя первый подходящий на каждый вопрос."""
    if not rows:
        return rows
    out = []
    seen = set()
    for row in rows:
        if not _suitable(row):
            continue
        q = row.get('q') if isinstance(row, dict) else getattr(row, 'q', None)
        if q in seen:
            continue
        seen.add(q)
        out.append(row)
    return out
