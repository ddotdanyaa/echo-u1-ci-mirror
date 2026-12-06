"""V4 U94.7 (М7, этап 2), part 1: cm_kind.py reads the text through the probe door only. ``analyze(`` is called directly nowhere in cm_kind.py (it stood 44 times):
every reading is ``probe('analyze', text, state=..., settings=...)`` (cm_probes.PROBES), the judge's own ``_analyze`` counts them. Same verdicts: the real controller still judges a final
and names the row (the third test), the counts of tests/test_k_one_reading.py are the whole lock. Source reading by AST."""
import ast
import os
from pathlib import Path

_ECHO = Path(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))) / 'echo_sync'


def calls_of(name, filename):
    tree = ast.parse((_ECHO / filename).read_text(encoding='utf-8'))
    return [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Call) and ((isinstance(n.func, ast.Name) and n.func.id == name)
            or (isinstance(n.func, ast.Attribute) and n.func.attr == name))]


def test_cm_kind_calls_analyze_directly_nowhere():
    lines = calls_of('analyze', 'cm_kind.py')
    assert not lines, f'U94.7: cm_kind.py calls analyze( directly {len(lines)} times (lines {lines[:12]}...): they must be probe("analyze", ...)'


def test_cm_kind_still_reads_through_the_probe_door():
    assert len(calls_of('probe', 'cm_kind.py')) >= 40, 'U94.7: the readings of cm_kind.py are not routed through probe(...)'


def test_the_probe_door_has_exactly_one_analyze():
    assert len(calls_of('analyze', 'cm_probes.py')) == 1
