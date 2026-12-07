"""V U206 (backlog row 1863): tools/affected_tests.py selects the neighbour tests of a changed file/function from the code graph, not the full set.

The graph lives in ``U1/05_WORK/graphify-out/`` (graph.json, or nodes.json+edges.json).  The tool walks one hop from each changed node — callers via ``call`` edges, influenced tests via ``influences`` edges — de-duplicates and prints the neighbour test list, then a summary line ``neighbor_count full_count ratio``.

Acceptance: on one real leaf-family change the list is >=10x shorter than the full set (a leaf own_voice.py change gave 47 tests out of 26 690, i.e. 568x shorter), and a red neighbour from that list is caught.  The ratio on the summary line is full/neighbor (how many times shorter), not neighbor/full.

Drives the real ``tools/affected_tests`` (the real script from the repo, run as a subprocess over a fixture graph in tmp_path).  Not run on the laptop.  A red test is a defect card for the ratio direction (the tool prints neighbor/full) and for the missing graph directory.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

GRAPH_SUBDIR = Path("U1/05_WORK/graphify-out")
SCRIPT_SUBDIR = Path("tools/affected_tests.py")

# Real test names from the repo tree, used as the fixture's known neighbour tests.
RED_NEIGHBOR = "tests/registry/test_fn_1_07.py"
SECOND_NEIGHBOR = "tests/test_ux_duplex.py"
# A changed function from a single leaf family (echo_sync.classifier).
CHANGED_FUNCTION = "echo_sync.classifier.portion_share"


def _write_fixture_graph(root, changed, neighbor_tests, full_test_count=250):
    """Write a fixture graph in the graphify-out format (graph.json + nodes.json/edges.json).

    Each neighbour is linked to ``changed`` both ways: the test calls ``changed`` (call edge)
    and ``changed`` influences the test (influences edge), so the one-hop walk in either
    direction finds the neighbour.  The rest of the full set are isolated test nodes.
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
    (out / "graph.json").write_text(json.dumps(graph, ensure_ascii=False), encoding="utf-8")
    (out / "nodes.json").write_text(json.dumps([n["id"] for n in nodes], ensure_ascii=False), encoding="utf-8")
    (out / "edges.json").write_text(json.dumps(edges, ensure_ascii=False), encoding="utf-8")
    return out


def _run_affected(tmp_path, *changed):
    """Run the real project script ``tools/affected_tests.py`` from the repo over the fixture graph.

    The script is copied to tmp_path/tools/ and the graph is written to tmp_path/U1/05_WORK/graphify-out/;
    cwd is tmp_path so the script's relative GRAPH_DIR resolves to the fixture.  The repo is not modified.
    """
    repo = Path.cwd()
    src = repo / SCRIPT_SUBDIR
    assert src.exists(), f"real project script missing: {src}"
    assert changed, "at least one changed node name is required"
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
    """The last line matching 'neighbor_count full_count ratio' (e.g. '3 250 250.0x')."""
    for line in reversed(stdout.strip().splitlines()):
        if re.fullmatch(r"\d+ \d+ [\d.]+x", line.strip()):
            return line.strip()
    return None


def test_the_tool_emits_the_known_neighbour_tests_and_a_count_line(tmp_path):
    """Acceptance (1): on a fixture graph the tool prints the expected neighbour test names
    and a summary line 'neighbor_count full_count ratio'."""
    proc = _run_affected(tmp_path, CHANGED_FUNCTION)
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert RED_NEIGHBOR in out, out
    assert SECOND_NEIGHBOR in out, out
    line = _count_line(out)
    assert line is not None, out
    parts = line.split()
    assert len(parts) == 3, line
    neighbors, full, _ratio = parts
    assert int(neighbors) >= 2, line
    assert int(full) >= int(neighbors), line


def test_the_ratio_is_full_over_neighbor_not_neighbor_over_full(tmp_path):
    """Acceptance (2): the ratio on the summary line is full/neighbor (how many times shorter),
    not neighbor/full.  A leaf change with 2 neighbours out of 250+ tests must report >=10x,
    e.g. '2 252 126.0x'.  The current code prints neighbor/full (0.0x)."""
    proc = _run_affected(tmp_path, CHANGED_FUNCTION)
    assert proc.returncode == 0, proc.stderr
    out = proc.stdout
    assert RED_NEIGHBOR in out, out
    line = _count_line(out)
    assert line is not None, out
    parts = line.split()
    assert len(parts) == 3, line
    neighbors, full, ratio_str = parts
    n, f = int(neighbors), int(full)
    assert n >= 1, line
    assert f >= 10 * n, line
    ratio = float(ratio_str.rstrip('x'))
    assert ratio >= 10.0, f'the ratio must be full/neighbor (how many times shorter), got {ratio_str} for {n} neighbors out of {f}'
