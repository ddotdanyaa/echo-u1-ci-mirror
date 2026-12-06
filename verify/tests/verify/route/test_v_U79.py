"""V U79 (P1): the road of Codex is written in ONE file, so that a changed route is a change of one file («подмена маршрута правит один файл»).

Red on claude/one: the address of the Codex backend (a string constant with ``chatgpt.com``) stands in three files of ``echo_sync`` (fast_text.py, generator.py, ws_transport.py).
The decision (coordinator, 06 Dec, P2): the one file is ``echo_sync/codex_road.py``; the other files take the address from it. Docstrings and comments do not count, only string
constants of the code. The other half of the row, «Codex молчит: the reserve road is asked at NEXT_ROAD_S, not at 8.5 s», is held by tests/test_roads_channel.py (green) and is a keep-green of the card.
Not run on the laptop.
"""
import ast
import pathlib

import echo_sync

ROOT = pathlib.Path(echo_sync.__file__).resolve().parent
MARKS = ('chatgpt.com',)


def _docstrings(tree):
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(getattr(first, 'value', None), ast.Constant):
                found.add(id(first.value))
    return found


def _owners():
    owners = {}
    for path in sorted(ROOT.glob('*.py')):
        tree = ast.parse(path.read_text(encoding='utf-8'))
        skip = _docstrings(tree)
        lines = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in skip and any(m in n.value for m in MARKS)]
        if lines:
            owners[path.name] = lines
    return owners


def test_the_address_of_the_codex_backend_is_a_constant_of_one_file_only():
    owners = _owners()
    assert sorted(owners) == ['codex_road.py'], 'U79: the Codex address is written in %s; it must be in codex_road.py alone' % sorted(owners)
