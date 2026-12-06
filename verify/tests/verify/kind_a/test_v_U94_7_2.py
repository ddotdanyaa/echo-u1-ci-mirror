"""V4 U94.7 / U94.1 (М1+М7), part 3: classifier.py has no side doors of the kind: no public ``classify`` beside the judge (it is called by tests only), no second
definition of ``g3_decision_for`` (it stands twice in the file, both call analyze), and ``analyze(`` is called from classifier.py exactly once (the friend's question
over the owner's words, ``_question_over_owner``). The lock of tests/test_k_one_reading.py (READERS) is the whole count."""
import ast
import os
from pathlib import Path

_SRC = Path(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))) / 'echo_sync' / 'classifier.py'


def _tree():
    return ast.parse(_SRC.read_text(encoding='utf-8'))


def test_classify_is_not_defined_in_the_classifier():
    names = [n.name for n in _tree().body if isinstance(n, ast.FunctionDef)]
    assert 'classify' not in names, 'U94.1: classifier.classify is a second entrance of the kind beside the judge'


def test_g3_decision_for_is_defined_at_most_once_and_does_not_call_analyze():
    defs = [n for n in _tree().body if isinstance(n, ast.FunctionDef) and n.name == 'g3_decision_for']
    assert not defs, f'U94.1: g3_decision_for stands {len(defs)} times in classifier.py (a measuring helper of a card, called by no product code)'


def test_analyze_is_called_once_inside_the_classifier():
    calls = [n.lineno for n in ast.walk(_tree()) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == 'analyze']
    assert len(calls) == 1, f'U94.7: classifier.py calls analyze( {len(calls)} times (lines {calls}), the lock wants 1'
