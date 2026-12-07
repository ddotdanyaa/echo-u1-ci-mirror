import math
import re


def grade(question, answer):
    """L4 track meter: hit an ``accept`` pattern and no ``reject`` pattern -> 'верно';
    a hit with a reject -> 'смотреть'; no hit -> 'неверно'."""
    if not answer:
        return 'неверно'
    hit = any(re.search(p, answer, re.I | re.S) for p in question.get('accept', []))
    miss = any(re.search(p, answer, re.I | re.S) for p in question.get('reject', []))
    if not hit:
        return 'неверно'
    if miss:
        return 'смотреть'
    return 'верно'


def wilson(k, n, z=1.96):
    """95 % Wilson interval for k successes out of n; (0.0, 0.0) when n == 0."""
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    denom = 1 + z * z / n
    c = (p + z * z / (2 * n)) / denom
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return (c - h, c + h)


def score(questions, answers):
    """Count ``given`` (non-empty text) and ``correct`` (grade == 'верно') apart,
    each with its Wilson interval over the asked questions."""
    n = len(questions)
    given = 0
    correct = 0
    review = 0
    for q in questions:
        text = answers.get(q['id'])
        if isinstance(text, str) and text.strip():
            given += 1
            g = grade(q, text)
            if g == 'верно':
                correct += 1
            elif g == 'смотреть':
                review += 1
    return {
        'n': n,
        'given': given,
        'correct': correct,
        'review': review,
        'given_ci': wilson(given, n),
        'correct_ci': wilson(correct, n),
    }
