"""V R31-2 (backlog row 1625): «СНИМОК» banner in the copies of the registry. Acceptance: «ни одна копия не называет себя реестром» —
a copy of BACKLOG_ECHO.md that does not carry the «СНИМОК от …, не очередь; рабочий — 05_WORK/BACKLOG_ECHO.md» banner in its first 15 lines
must be flagged by the registry check (tools/gate/registry.check_registry). Drives the real registry checker on a temporary copy; the
row says the check lives in tools/link_check.py, but the real entry point the gate calls is check_registry. Not a measurement of a call."""
import sys
import textwrap
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tools.gate.registry import check_registry                          # noqa: E402


def test_a_copy_without_the_snapshot_banner_is_flagged(tmp_path):
    """Acceptance: «ни одна копия не называет себя реестром». A file that calls itself a registry (the word «реестр» in its
    first lines) but has no «СНИМОК» banner in the first 15 lines must be reported by check_registry as a problem."""
    copy = tmp_path / 'COPY_BACKLOG.md'
    copy.write_text(textwrap.dedent('''
        # Реестр бэклога echo-u1
        | E01 | first row | see [ok](exists.md) |
        Дальше: E01. Снимок 05.11 22:30.
    ''').lstrip(), encoding='utf-8')
    (tmp_path / 'exists.md').write_text('x')
    probs = check_registry(copy, root=tmp_path)
    kinds = {p['kind'] for p in probs}
    assert 'no_snapshot_banner' in kinds, (
        f'a copy that calls itself a registry without the СНИМОК banner must be flagged as no_snapshot_banner; got {kinds}'
    )


def test_a_copy_with_the_snapshot_banner_is_not_flagged_for_it(tmp_path):
    """A copy that carries the «СНИМОК» banner in the first 15 lines must NOT be flagged as no_snapshot_banner."""
    copy = tmp_path / 'COPY_BACKLOG.md'
    copy.write_text(textwrap.dedent('''
        СНИМОК от 05.11 22:30, не очередь; рабочий — 05_WORK/BACKLOG_ECHO.md
        # Реестр бэклога echo-u1
        | E01 | first row | see [ok](exists.md) |
        Дальше: E01. Снимок 05.11 22:30.
    ''').lstrip(), encoding='utf-8')
    (tmp_path / 'exists.md').write_text('x')
    probs = check_registry(copy, root=tmp_path)
    kinds = {p['kind'] for p in probs}
    assert 'no_snapshot_banner' not in kinds, (
        f'a copy with the СНИМОК banner must not be flagged no_snapshot_banner; got {kinds}'
    )
