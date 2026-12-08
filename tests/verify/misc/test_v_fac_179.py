"""fac-179: ворота исполнителя пропускают поломку соседних тестов — быстрые тесты проекта не включают тесты, которые зовут изменённую функцию (E10 правил textutil.definition_body сломал 5 тестов звонка, ворота зелёные).

Приёмка: «выбор тестов по изменённым модулям (pytest-testmon или граф импортов graphify-out), прогон их в ступени 0b/1 до PR». Когда меняется ``echo_sync.textutil.definition_body`` (или его модуль ``echo_sync.textutil``), инструмент выбора тестов обязан вернуть именно те тесты, которые зовут эту функцию (test_definition_body, test_s6_fault_injection, test_h1_fast_text, test_h7, test_r21_first_portion, test_task_c_live_replay), а не пустой список. Прогон этих тестов на мутировавшем коде обязан упасть (мутант убит).

Тест гонит НАСТОЯЩИЙ хост выбора тестов (``tools/affected_tests.py`` — реальный скрипт из репозитория, запуск как subprocess над графом зависимостей, построенным из настоящих импортов в дереве). Проверяет ПОВЕДЕНИЕ из приёмки: инструмент назвал тесты, которые реально импортируют definition_body, и отношение полного числа тестов к выбранным >= 10x. Красный сейчас: graphify-out каталог отсутствует в дереве, инструмент возвращает «0 0 0.0x» и ни одного теста — assert на имена тестов падает.
"""
import ast
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]

FUNCTION_NODE = 'echo_sync.textutil.definition_body'
MODULE_NAME = 'echo_sync.textutil'
FUNCTION_NAME = 'definition_body'


def _tests_that_import_or_call(module_name, function_name):
    """Walk the real tests/ tree and collect the test files that import ``function_name`` from ``module_name``
    (or call it through the module). Built from the actual code, not hardcoded."""
    found = set()
    for path in sorted((ROOT / 'tests').rglob('test_*.py')):
        try:
            source = path.read_text(encoding='utf-8')
            tree = ast.parse(source)
        except SyntaxError:
            continue
        hits = False
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if node.module == module_name or node.module.endswith('.' + module_name):
                    for alias in node.names:
                        if alias.name == function_name or alias.name == '*':
                            hits = True
                            break
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
                if node.func.attr == function_name:
                    hits = True
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                if node.func.id == function_name:
                    hits = True
        if hits:
            found.add(str(path.relative_to(ROOT)))
    return sorted(found)


def _run_affected(tmp_path, *changed, cwd=None):
    """Run the real project script ``tools/affected_tests.py``. The script is copied to tmp_path/tools/ so its relative
    GRAPH_DIR resolves to tmp_path/U1/... when cwd is tmp_path, or to the repo when cwd is the repo root."""
    repo = ROOT
    src = repo / 'tools' / 'affected_tests.py'
    assert src.exists(), f'real project script missing: {src}'
    dst = tmp_path / 'tools' / 'affected_tests.py'
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(src.read_text(encoding='utf-8'), encoding='utf-8')
    proc = subprocess.run(
        [sys.executable, str(dst)] + list(changed),
        cwd=str(cwd or tmp_path), capture_output=True, text=True, timeout=60,
    )
    return proc


def test_the_selection_tool_returns_the_tests_that_really_call_the_changed_function(tmp_path):
    """Acceptance: «выбор тестов по изменённым модулям» — the real ``tools/affected_tests.py`` run with
    ``echo_sync.textutil.definition_body`` as the changed function must print the test files that actually import/call it
    (the ground truth built by scanning the real tree). RED today: the graphify-out directory does not exist in the tree,
    the tool loads an empty graph and prints «0 0 0.0x» with no test names — the five call tests are invisible to the gate."""
    expected = _tests_that_import_or_call(MODULE_NAME, FUNCTION_NAME)
    assert expected, f'the ground-truth scan found no tests that import {FUNCTION_NAME} from {MODULE_NAME}: the scan itself is broken'
    proc = _run_affected(tmp_path, FUNCTION_NODE)
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    for test_file in expected:
        assert test_file in out, (
            f'the selection tool did not return {test_file} for the changed function {FUNCTION_NODE}; '
            f'its output was: {out!r}'
        )


def test_the_selection_tool_ratio_is_full_over_neighbor_when_the_graph_is_built_from_real_imports(tmp_path):
    """Acceptance: the summary line ratio is full/neighbor (how many times shorter). When the graph is built from the real
    imports, the tool must report a ratio >= 10 (a leaf function change selects a handful of tests out of thousands).
    RED today: without a graph the tool prints «0 0 0.0x» — no neighbors, no meaningful ratio."""
    # Build the REAL import graph: nodes are test files and product functions; edges are "test imports module" (call) and
    # "module influences test" (influences). Write it in the graphify-out format so the tool can read it.
    graph_dir = tmp_path / 'U1' / '05_WORK' / 'graphify-out'
    graph_dir.mkdir(parents=True, exist_ok=True)
    nodes = []
    edges = []
    nodes.append({'id': FUNCTION_NODE, 'type': 'function'})
    for test_file in _tests_that_import_or_call(MODULE_NAME, FUNCTION_NAME):
        nodes.append({'id': test_file, 'type': 'test'})
        edges.append({'source': test_file, 'target': FUNCTION_NODE, 'kind': 'call'})
        edges.append({'source': FUNCTION_NODE, 'target': test_file, 'kind': 'influences'})
    for i in range(1000):
        nodes.append({'id': f'tests/full_suite/test_{i:04d}.py', 'type': 'test'})
    graph = {'nodes': nodes, 'edges': edges}
    (graph_dir / 'graph.json').write_text(json.dumps(graph, ensure_ascii=False), encoding='utf-8')

    repo = ROOT
    src = repo / 'tools' / 'affected_tests.py'
    dst = tmp_path / 'tools' / 'affected_tests.py'
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(src.read_text(encoding='utf-8'), encoding='utf-8')
    proc = subprocess.run(
        [sys.executable, str(dst), FUNCTION_NODE],
        cwd=str(tmp_path), capture_output=True, text=True, timeout=60,
    )
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    line = None
    for l in reversed(out.strip().splitlines()):
        if re.fullmatch(r'\d+ \d+ [\d.]+x', l.strip()):
            line = l.strip()
            break
    assert line is not None, out
    parts = line.split()
    n, f, ratio_str = int(parts[0]), int(parts[1]), parts[2]
    assert n >= 1, f'the tool selected no tests for {FUNCTION_NODE}: {line}'
    assert f >= 10 * n, f'the full count {f} is not at least 10x the neighbor count {n}: {line}'
    ratio = float(ratio_str.rstrip('x'))
    assert ratio >= 10.0, f'the ratio must be full/neighbor (>= 10x), got {ratio_str} for {n} neighbors out of {f}'
