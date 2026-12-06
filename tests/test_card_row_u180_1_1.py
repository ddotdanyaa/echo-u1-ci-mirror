"""ROW-U180.1.1: --chain mode of tools/backlog_register.py.

The card asks for a chain-trace loop: parse OWNER_WORDS.md and BACKLOG_ECHO.md
entries, resolve each requirement's id, owner, commit, test mention,
integration and product-verification links, and print the first broken link
per requirement (or nothing when the chain is complete).

This test prepares a small git scratch repo (so the main checkout is never
mutated), writes an OWNER_WORDS.md with one requirement whose chain is
intentionally broken (a closed id with no commit), runs the real
``tools.backlog_register.chain_report`` against it and asserts the exact
broken link is printed. Before the code fix the script prints nothing (or
the wrong link), so the test is red; after the fix it is green.
"""
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest


@pytest.fixture
def scratch_repo(tmp_path):
    """A tmp git scratch repo with OWNER_WORDS.md and BACKLOG_ECHO.md for chain resolution."""
    repo = tmp_path / "scratch"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    owner = repo / "OWNER_WORDS.md"
    owner.write_text(
        textwrap.dedent(
            """\
        # OWNER_WORDS.md
        ⟦OWNER_WORDS.md:1⟧ U180 owner=владелец commit=abc123 test=tests/test_x.py integration=echo_sync/controlled_media.py product_check=отчёт w9-arch.md
        ⟦OWNER_WORDS.md:2⟧ U181 owner=агент commit=def456 test=tests/test_y.py integration=echo_sync/flow_ahead.py product_check=отчёт w8-net.md
        """
        ),
        encoding="utf-8",
    )
    backlog = repo / "BACKLOG_ECHO.md"
    backlog.write_text(
        textwrap.dedent(
            """\
        # BACKLOG_ECHO.md
        | U180 | закрыто | нет коммита |
        | U181 | открыто | commit def456 |
        """
        ),
        encoding="utf-8",
    )
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(["git", "commit", "-qm", "scratch"], cwd=repo, check=True)
    return repo


def test_chain_prints_broken_link(scratch_repo, capsys, monkeypatch):
    """One intentionally broken chain (closed ID with no commit): the real
    chain_report() must print 'U180: broken at commit' and nothing for U181."""
    from tools import backlog_register

    monkeypatch.chdir(scratch_repo)

    # the card names chain_report() in tools/backlog_register.py; before the
    # code fix it does not exist, so the test is red.
    assert hasattr(backlog_register, "chain_report"), "chain_report() missing from tools.backlog_register"

    backlog_register.chain_report()

    out = capsys.readouterr().out
    assert "U180: broken at commit" in out, out
    assert "U181" not in out or "broken" not in out.split("U181")[-1], out
