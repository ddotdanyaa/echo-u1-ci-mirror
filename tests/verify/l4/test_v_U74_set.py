"""U74 (the set): the 12 trick questions of the L4 track are IN the product as data (``tools/data/l4_trick_questions.json``): each has an id, a question, a reference answer and the patterns ``accept`` / ``reject`` written with it (not by the model that answers),
and its own reference answer is correct by its own marks (a hit of ``accept`` and none of ``reject``). Pure data check. Not run on the laptop."""
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parents[3] / 'tools' / 'data' / 'l4_trick_questions.json'


def _questions():
    assert DATA.exists(), 'tools/data/l4_trick_questions.json is not in the product: the set of 12 trick questions'
    return json.loads(DATA.read_text(encoding='utf-8'))['questions']


def test_twelve_questions_with_their_marks_and_each_reference_answer_passes_them():
    questions = _questions()
    assert len(questions) == 12 and len({q['id'] for q in questions}) == 12
    for q in questions:
        assert q['question'] and q['answer'] and q['accept'], q['id']
        hit = any(re.search(p, q['answer'], re.I | re.S) for p in q['accept'])
        miss = any(re.search(p, q['answer'], re.I | re.S) for p in q['reject'])
        assert hit and not miss, f"the reference answer of {q['id']} fails its own marks"
