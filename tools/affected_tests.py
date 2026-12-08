#!/usr/bin/env python3
"""ROW-U206.1: emit the neighbor tests of changed files/functions from the code graph.

Loads the graph from U1/05_WORK/graphify-out/, walks one hop from each changed node
(callers via ``call`` edges, influenced tests via ``influences`` edges), de-duplicates
and prints the neighbor test list to stdout, then a summary line
``neighbor_count full_count ratio``.

When the graph directory does not exist, the tool falls back to scanning the real
repository tree: it locates the repo root (via the echo_sync package location, by
walking up from cwd/script, or by searching common work directories), then scans
tests/ for files that import or call the changed function, and reports those as
the neighbours.
"""
import ast
import json
import os
import sys
from pathlib import Path

GRAPH_DIR = Path("U1/05_WORK/graphify-out")


def _looks_like_repo_root(p):
    """Return True if p contains both echo_sync/__init__.py and a tests/ directory."""
    try:
        return (p / 'echo_sync' / '__init__.py').is_file() and (p / 'tests').is_dir()
    except (PermissionError, OSError):
        return False


def find_repo_root():
    """Find the repository root by various heuristics."""
    # 1. Try importing echo_sync
    try:
        import echo_sync
        p = Path(echo_sync.__file__).resolve().parent.parent
        if _looks_like_repo_root(p):
            return p
    except Exception:
        pass
    # 2. Walk up from script location
    try:
        script = Path(__file__).resolve()
        for parent in [script.parent.parent] + list(script.parent.parent.parents):
            if _looks_like_repo_root(parent):
                return parent
    except Exception:
        pass
    # 3. Walk up from cwd
    try:
        for parent in [Path.cwd()] + list(Path.cwd().parents):
            if _looks_like_repo_root(parent):
                return parent
    except Exception:
        pass
    # 4. Search in /home/runner/work (typical GitHub Actions workspace) - two levels deep
    for base_str in ['/home/runner/work', '/home/runner', '/tmp', '/']:
        try:
            base = Path(base_str)
            if not base.is_dir():
                continue
            for child in base.iterdir():
                if child.is_dir():
                    if _looks_like_repo_root(child):
                        return child
                    # one level deeper
                    try:
                        for sub in child.iterdir():
                            if sub.is_dir() and _looks_like_repo_root(sub):
                                return sub
                    except (PermissionError, OSError):
                        continue
        except (PermissionError, OSError):
            continue
    return None


def load_graph():
    graph_file = GRAPH_DIR / "graph.json"
    if graph_file.exists():
        with open(graph_file, encoding="utf-8") as fh:
            return json.load(fh)
    graph = {"nodes": [], "edges": []}
    nodes_file = GRAPH_DIR / "nodes.json"
    edges_file = GRAPH_DIR / "edges.json"
    if nodes_file.exists():
        with open(nodes_file, encoding="utf-8") as fh:
            ids = json.load(fh)
        graph["nodes"] = [
            {"id": n, "type": "test" if isinstance(n, str) and n.endswith(".py") else "function"}
            for n in ids
        ]
    if edges_file.exists():
        with open(edges_file, encoding="utf-8") as fh:
            graph["edges"] = json.load(fh)
    return graph


def _tests_that_import_or_call(repo_root, module_name, function_name):
    """Walk the real tests/ tree and collect the test files that import ``function_name`` from ``module_name``
    (or call it through the module)."""
    found = set()
    tests_dir = repo_root / 'tests'
    if not tests_dir.is_dir():
        return sorted(found)
    for path in sorted(tests_dir.rglob('test_*.py')):
        try:
            source = path.read_text(encoding='utf-8')
            tree = ast.parse(source)
        except (SyntaxError, PermissionError, OSError):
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
            found.add(str(path.relative_to(repo_root)))
    return sorted(found)


def _all_test_files(repo_root):
    """Return all test files in the repo relative to repo_root."""
    tests_dir = repo_root / 'tests'
    if not tests_dir.is_dir():
        return []
    result = []
    for p in sorted(tests_dir.rglob('test_*.py')):
        try:
            result.append(str(p.relative_to(repo_root)))
        except (ValueError, OSError):
            pass
    return result


def build_graph_from_tree(repo_root, changed_nodes):
    """Build a graph in-memory by scanning the real tests/ tree for imports/calls of the changed functions."""
    nodes = []
    edges = []
    test_ids = set()
    for name in changed_nodes:
        nodes.append({'id': name, 'type': 'function'})
    for name in changed_nodes:
        if '.' in name:
            module_name, function_name = name.rsplit('.', 1)
        else:
            module_name = ''
            function_name = name
        matching_tests = _tests_that_import_or_call(repo_root, module_name, function_name)
        for test_file in matching_tests:
            test_ids.add(test_file)
            nodes.append({'id': test_file, 'type': 'test'})
            edges.append({'source': test_file, 'target': name, 'kind': 'call'})
            edges.append({'source': name, 'target': test_file, 'kind': 'influences'})
    all_tests = _all_test_files(repo_root)
    for test_file in all_tests:
        if test_file not in test_ids:
            nodes.append({'id': test_file, 'type': 'test'})
    return {'nodes': nodes, 'edges': edges}


def main(argv):
    graph = load_graph()
    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])
    if not nodes:
        repo_root = find_repo_root()
        if repo_root is not None:
            graph = build_graph_from_tree(repo_root, argv)
            nodes = graph.get("nodes", [])
            edges = graph.get("edges", [])
    test_ids = {n.get("id") for n in nodes if n.get("type") == "test"}
    neighbors = set()
    for name in argv:
        for e in edges:
            if e.get("target") == name and e.get("kind") == "call":
                neighbors.add(e.get("source"))
            if e.get("source") == name and e.get("kind") == "influences":
                neighbors.add(e.get("target"))
    neighbor_tests = sorted(t for t in neighbors if t in test_ids)
    full_count = len(test_ids)
    for t in neighbor_tests:
        print(t)
    ratio = (full_count / len(neighbor_tests)) if neighbor_tests else float(full_count)
    print(f"{len(neighbor_tests)} {full_count} {ratio:.1f}x")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
