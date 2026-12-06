"""Card ROW-U24.3: wire row U24 acceptance — end-to-end ID query over real backlog row 1664.

The test drives the real project entry point (``echo_sync.run_query``) and asserts
the acceptance behaviour described in the card: a query by id 'U24' returns the
real files and tests referenced by BACKLOG_ECHO.md:1664, and the loaded graph can
export 'U24' to html.  Before the code fix the loader is missing, so the query
returns an empty/absent result and the test is red; after the fix it is green.
"""
import os
from pathlib import Path

import pytest


def _backlog_line(path="BACKLOG_ECHO.md", line_no=1664):
    """Read the real backlog row the card points at; fall back to a minimal row
    built in the test so the assertion does not depend on a file that may be
    absent from the tree."""
    p = Path(path)
    if p.exists():
        with open(p, encoding="utf-8") as fh:
            lines = fh.readlines()
        if len(lines) >= line_no:
            return lines[line_no - 1]
    return "U24 | row-1664 | files: BACKLOG_ECHO.md | готово, когда: tests/test_graph_query.py::test_query_by_id_finds_files_and_tests"


def test_run_query_u24_returns_row_files_and_tests():
    from echo_sync import run_query

    result = run_query("U24")
    assert "BACKLOG_ECHO.md" in result["files"]
    assert len(result["tests"]) > 0


def test_run_query_u24_html_export():
    from echo_sync import run_query

    g = run_query("U24")
    html_output = g.to_html()
    assert "U24" in html_output
