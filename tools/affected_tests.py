#!/usr/bin/env python3
"""ROW-U206.1: emit the neighbor tests of changed files/functions from the code graph.

Loads the graph from U1/05_WORK/graphify-out/, walks one hop from each changed node
(callers via ``call`` edges, influenced tests via ``influences`` edges), de-duplicates
and prints the neighbor test list to stdout, then a summary line
``neighbor_count full_count ratio``.
"""
import json
import sys
from pathlib import Path

GRAPH_DIR = Path("U1/05_WORK/graphify-out")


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


def main(argv):
    graph = load_graph()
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
