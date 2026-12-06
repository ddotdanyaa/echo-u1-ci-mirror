"""V4 U94.7 (М7, этап 2), part 2: controlled_media.py, cm_question.py and cm_route.py read the text through the probe door only (9 + 1 + 1 direct ``analyze(`` calls
today): ``probe('analyze', text, state=..., settings=...)``. Source reading by AST."""
import ast
import os
from pathlib import Path

_ECHO = Path(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))) / 'echo_sync'


def calls_of(name, filename):
    tree = ast.parse((_ECHO / filename).read_text(encoding='utf-8'))
    return [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call) and ((isinstance(n.func, ast.Name) and n.func.id == name)
            or (isinstance(n.func, ast.Attribute) and n.func.attr == name))]


def test_controlled_media_calls_analyze_directly_nowhere():
    lines = calls_of('analyze', 'controlled_media.py')
    assert not lines, f'U94.7: controlled_media.py calls analyze( directly {len(lines)} times (lines {lines}): they must be probe("analyze", ...)'


def test_cm_question_and_cm_route_call_analyze_directly_nowhere():
    found = {name: calls_of('analyze', name) for name in ('cm_question.py', 'cm_route.py')}
    assert not any(found.values()), f'U94.7: direct analyze( calls remain: {found}'
