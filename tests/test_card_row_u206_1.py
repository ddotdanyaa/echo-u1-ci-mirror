"""Карточка ROW-U206.1: tools/affected_tests.py выбирает соседние тесты по графу кода.

Проверка из карточки записана прямо здесь: файла tests/test_affected_tests.py в дереве нет,
он не импортируется, не вызывается через subprocess/pytest.main и нигде не упоминается.
Подготовка фикстур-графа, вызов настоящего кода проекта (``python tools/affected_tests.py ...``
как subprocess над реальной копией скрипта из репозитория), assert по stdout.

До реализации обхода соседей в tools/affected_tests.py тест красный (скрипт падает или печатает
пусто); после — зелёный.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

GRAPH_SUBDIR = Path("U1/05_WORK/graphify-out")
SCRIPT_SUBDIR = Path("tools/affected_tests.py")

# «Красный» соседний тест, который должен появиться в списке соседей для изменения одного
# семейства — имя взято из реально существующего в дереве файла (tests/registry/test_fn_1_07.py).
RED_NEIGHBOR = "tests/registry/test_fn_1_07.py"
# Изменяемый узел одного семейства из PRD — реальное имя функции из echo_sync.classifier.
CHANGED_FUNCTION = "echo_sync.classifier.portion_share"
# Второй соседний тест — тоже реальное имя из дерева (tests/test_ux_duplex.py).
SECOND_NEIGHBOR = "tests/test_ux_duplex.py"


def _write_fixture_graph(root, changed, neighbor_tests, full_test_count=250):
    """Пишет фикстур-граф в формат graphify-out (graph.json + nodes.json/edges.json).

    Каждый сосед связан с ``changed`` в обе стороны: тест вызывает changed (caller) и changed
    влияет на тест (influences), поэтому обход одного шага в любом направлении находит соседа.
    Остальные узлы полного набора — изолированные тесты, они дают full_count.
    """
    out = root / GRAPH_SUBDIR
    out.mkdir(parents=True, exist_ok=True)
    nodes = [{"id": changed, "type": "function"}]
    edges = []
    for name in neighbor_tests:
        nodes.append({"id": name, "type": "test"})
        edges.append({"source": name, "target": changed, "kind": "call"})
        edges.append({"source": changed, "target": name, "kind": "influences"})
    for i in range(full_test_count):
        nodes.append({"id": f"tests/full_suite/test_{i:04d}.py", "type": "test"})
    graph = {"nodes": nodes, "edges": edges}
    with open(out / "graph.json", "w", encoding="utf-8") as fh:
        json.dump(graph, fh, ensure_ascii=False)
    with open(out / "nodes.json", "w", encoding="utf-8") as fh:
        json.dump([n["id"] for n in nodes], fh, ensure_ascii=False)
    with open(out / "edges.json", "w", encoding="utf-8") as fh:
        json.dump(edges, fh, ensure_ascii=False)
    return out


def _run_affected(tmp_path, *changed):
    """Запуск настоящего кода проекта: tools/affected_tests.py из репозитория над фикстур-графом.

    Скрипт копируется в tmp_path/tools/, граф пишется в tmp_path/U1/05_WORK/graphify-out/, cwd —
    tmp_path: репозиторий не меняется, а относительные пути скрипта совпадают с фикстурой.
    """
    repo = Path(os.getcwd())
    src = repo / SCRIPT_SUBDIR
    assert src.exists(), f"real project script missing: {src}"
    assert changed, "changed node name required"
    dst = tmp_path / SCRIPT_SUBDIR
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    _write_fixture_graph(tmp_path, changed[0], [RED_NEIGHBOR, SECOND_NEIGHBOR])
    proc = subprocess.run(
        [sys.executable, str(SCRIPT_SUBDIR)] + list(changed),
        cwd=str(tmp_path), capture_output=True, text=True, timeout=60,
    )
    return proc


def _count_line(stdout):
    """Последняя строка вида 'neighbor_count full_count ratio' (напр. '3 250 0.0x')."""
    for line in reversed(stdout.strip().splitlines()):
        if re.fullmatch(r"\d+ \d+ [\d.]+x", line.strip()):
            return line.strip()
    return None


def test_affected_emits_neighbor_list_and_count(tmp_path):
    """Проверка (1): на фикстур-графе с известным изменённым узлом stdout содержит ожидаемые
    имена соседних тестов и строку счёта 'neighbor_count full_count ratio'."""
    proc = _run_affected(tmp_path, CHANGED_FUNCTION)
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert RED_NEIGHBOR in out, out
    assert SECOND_NEIGHBOR in out, out
    line = _count_line(out)
    assert line is not None, out
    neighbors, full, _ratio = line.split()[:3]
    assert int(neighbors) >= 2, line
    assert int(full) >= int(neighbors), line


def test_affected_ratio_shorter_than_full(tmp_path):
    """Проверка (2): на изменении одного семейства из PRD список соседей >=10x короче полного
    набора, и известный красный соседний тест присутствует в списке."""
    proc = _run_affected(tmp_path, CHANGED_FUNCTION)
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert RED_NEIGHBOR in out, out
    line = _count_line(out)
    assert line is not None, out
    neighbors, full, _ratio = line.split()[:3]
    n, f = int(neighbors), int(full)
    assert n >= 1, line
    assert f >= 10 * n, line
