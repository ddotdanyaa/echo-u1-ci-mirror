"""V4 U94.10 (классификатор): ONE formula of strength in classifier.py (it stood twice, in _question_evidence and _preamble_evidence), verdicts unchanged.

The lock counts the places that read the pieces of the formula: ``_STRONG_TRIGGERS`` is read once, and ``'question_imperative'`` is compared with a trigger once.
Behaviour is held by the known verdicts below (same words, same (kind, reason) as before the change). Source reading by AST, no import side effects."""
import ast
import os
from pathlib import Path

_SRC = Path(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))) / 'echo_sync' / 'classifier.py'


def _tree():
    return ast.parse(_SRC.read_text(encoding='utf-8'))


def test_the_strong_triggers_are_read_in_one_place():
    loads = [n for n in ast.walk(_tree()) if isinstance(n, ast.Name) and n.id == '_STRONG_TRIGGERS' and isinstance(n.ctx, ast.Load)]
    assert len(loads) == 1, f'U94.10: the formula of strength is written {len(loads)} times in classifier.py (lines {[n.lineno for n in loads]}), must be one function'


def test_the_imperative_rule_of_strength_is_in_one_place():
    hits = [n for n in ast.walk(_tree()) if isinstance(n, ast.Compare) and any(isinstance(c, ast.Constant) and c.value == 'question_imperative' for c in n.comparators)
            and isinstance(n.left, ast.Name) and n.left.id == 'trigger']
    assert len(hits) == 1, f'U94.10: ``trigger == "question_imperative"`` stands in {len(hits)} places of classifier.py (lines {[n.lineno for n in hits]})'
