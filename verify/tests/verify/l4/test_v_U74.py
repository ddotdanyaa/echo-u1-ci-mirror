"""U74: the set of trick questions of the L4 track (12 questions: a false premise, a condition, a number, a negation) is IN the product and is marked by patterns written with it, not by the model that answers; ``tools/l4_score.py`` counts
``given`` (the model said something) and ``correct`` (the grade is «верно») APART, each with the 95 % Wilson interval, over the asked questions: an answer that breaks the condition of its question is given and not correct.

``grade(question, answer)`` is the rule of the track's own meter (hit of an ``accept`` pattern and no ``reject`` pattern -> «верно»; a hit with a reject -> «смотреть»; no hit -> «неверно»). ``score(questions, answers)`` takes answers as {id: text or None}.
Pure functions of the product's tools on the set's own fixed answers. Not run on the laptop."""
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / 'tools' / 'data' / 'l4_trick_questions.json'
TOOL = ROOT / 'tools' / 'l4_score.py'


def _tool():
    assert TOOL.exists(), 'tools/l4_score.py is not in the product: the numbers «given» and «correct» are not counted'
    spec = importlib.util.spec_from_file_location('l4_score', TOOL)
    module = importlib.util.module_from_spec(spec)
    sys.modules['l4_score'] = module
    spec.loader.exec_module(module)
    return module


def _questions():
    assert DATA.exists(), 'tools/data/l4_trick_questions.json is not in the product: the set of 12 trick questions'
    return json.loads(DATA.read_text(encoding='utf-8'))['questions']


def test_grade_of_the_own_answer_of_each_question_is_correct():
    tool, questions = _tool(), _questions()
    assert [tool.grade(q, q['answer']) for q in questions] == ['верно'] * 12


def test_given_and_correct_are_counted_apart_each_with_an_interval():
    tool, questions = _tool(), _questions()
    answers = {q['id']: q['answer'] for q in questions[:7]}
    answers.update({q['id']: 'Не уверен, скорее всего что-то другое.' for q in questions[7:9]})       # given, and the condition broken
    answers.update({q['id']: None for q in questions[9:]})                                              # not given
    got = tool.score(questions, answers)
    assert (got['n'], got['given'], got['correct']) == (12, 9, 7), got
    for key, (lo, hi) in (('given_ci', (0.468, 0.911)), ('correct_ci', (0.320, 0.807))):
        assert abs(got[key][0] - lo) < 0.005 and abs(got[key][1] - hi) < 0.005, (key, got[key])
