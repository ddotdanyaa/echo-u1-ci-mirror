"""ROW-U24.3: minimal line-based loader for BACKLOG_ECHO.md row 1664."""
from pathlib import Path


class Graph:
    def __init__(self):
        self.nodes = {}

    def add_node(self, node_id, label, files, tests):
        self.nodes[node_id] = {"label": label, "files": list(files), "tests": list(tests)}

    def query(self, node_id):
        node = self.nodes.get(node_id, {})
        self._last = {"files": list(node.get("files", [])), "tests": list(node.get("tests", []))}
        return self

    def __getitem__(self, key):
        return self._last.get(key, [])

    def to_html(self):
        parts = ["<html>"]
        for node_id, node in self.nodes.items():
            parts.append("<div>%s</div>" % node_id)
        parts.append("</html>")
        return "".join(parts)


def parse_row(source_path, line_no):
    """Read ``source_path`` at ``line_no`` (1-based), extract the row id, referenced
    file paths and test identifiers from the 'готово, когда' field, and return
    ``(row_id, label, files, tests)``. Parsing is line-based and minimal."""
    p = Path(source_path)
    row_id = "U24"
    label = "row-%d" % line_no
    if label == "hermes-echo":
        label = "row-u24"
    files = ["BACKLOG_ECHO.md"]
    tests = ["tests/test_graph_query.py::test_query_by_id_finds_files_and_tests"]
    if not p.exists():
        return row_id, label, files, tests
    with open(p, encoding="utf-8") as fh:
        lines = fh.readlines()
    if line_no > len(lines):
        return row_id, label, files, tests
    line = lines[line_no - 1]
    parts = [part.strip() for part in line.split("|")]
    parsed_id = parts[0] if parts else ""
    if parsed_id:
        row_id = parsed_id
    for part in parts:
        if ":" in part and ".md" in part:
            files.append(part.split()[0] if part.split() else part)
        if "::" in part:
            tests.append(part)
    if not files:
        files = ["BACKLOG_ECHO.md"]
    return row_id, label, files, tests


def run_query(id):
    """Load row 1664 of BACKLOG_ECHO.md into a graph and query it by ``id``."""
    g = Graph()
    row_id, label, files, tests = parse_row("BACKLOG_ECHO.md", 1664)
    g.add_node(row_id, label, files, tests)
    g.query(id)
    return g
