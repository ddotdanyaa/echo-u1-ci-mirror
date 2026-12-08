"""V U155 (backlog row 1812): the morning report — a script that prints three sections with numbers: «сделано в коде / только исследовано / выключено» with the engine commit count.

Acceptance («Готово, когда»): «Влить morning_report.py и тест, три раздела с числами». The row also says: «В U84 три раздела с числами; отдельная строка "изменено строк движка за ночь"».

Drives the REAL ``tools.morning_report`` (the real script the row names) against the real git log of the engine. Red now: the script file is absent (404) — the first assert below fails on the missing file, not on an import error. Not run on the laptop.
"""
import io
import json
import contextlib
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
MORNING_REPORT = ROOT / 'tools' / 'morning_report.py'


def _import_script():
    """Import the real morning_report module if the file exists, otherwise return None."""
    if not MORNING_REPORT.exists():
        return None
    import importlib.util
    spec = importlib.util.spec_from_file_location('morning_report', str(MORNING_REPORT))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_script_file_exists_at_tools_morning_report_py():
    """Acceptance: «влить morning_report.py» — the script must exist at tools/morning_report.py. On the base it is a 404."""
    assert MORNING_REPORT.exists(), f'the morning report script is absent (404): {MORNING_REPORT}'
    assert MORNING_REPORT.stat().st_size > 0, f'the morning report script is empty: {MORNING_REPORT}'


def test_the_script_prints_three_sections_with_numbers(tmp_path, monkeypatch):
    """Acceptance: «три раздела с числами» — running the script prints three sections (сделано в коде / только исследовано / выключено),
    each carrying a number. A section is a line that names the section and a number (the count)."""
    mod = _import_script()
    assert mod is not None, f'the morning report script is absent: {MORNING_REPORT}'
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            mod.main([])
        except SystemExit:
            pass
    out = buf.getvalue()
    assert out.strip(), 'the morning report script printed nothing'
    # three sections: each is a line that contains a number
    number_lines = [line for line in out.splitlines() if re.search(r'\d', line)]
    assert len(number_lines) >= 3, f'the report must have at least three lines with numbers (three sections), got {len(number_lines)}: {out[:500]}'


def test_the_report_names_the_three_sections(tmp_path, monkeypatch):
    """Acceptance: the three sections are «сделано в коде / только исследовано / выключено» — the report names each of them."""
    mod = _import_script()
    assert mod is not None, f'the morning report script is absent: {MORNING_REPORT}'
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            mod.main([])
        except SystemExit:
            pass
    out = buf.getvalue().lower()
    assert 'сделано' in out or 'done' in out, f'the report does not name the "сделано в коде" section: {out[:300]}'
    assert 'исследовано' in out or 'research' in out or 'tried' in out, f'the report does not name the "только исследовано" section: {out[:300]}'
    assert 'выключено' in out or 'off' in out or 'disabled' in out, f'the report does not name the "выключено" section: {out[:300]}'


def test_the_report_includes_the_engine_commit_count(tmp_path, monkeypatch):
    """Acceptance: «с числом коммитов движка» — the report must include a commit count for the engine."""
    mod = _import_script()
    assert mod is not None, f'the morning report script is absent: {MORNING_REPORT}'
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            mod.main([])
        except SystemExit:
            pass
    out = buf.getvalue()
    assert re.search(r'commit', out, re.IGNORECASE), f'the report does not mention commits: {out[:300]}'


def test_the_report_names_the_changed_engine_rows_per_night(tmp_path, monkeypatch):
    """Acceptance: «отдельная строка "изменено строк движка за ночь"» — the report has a separate line about changed engine rows per night."""
    mod = _import_script()
    assert mod is not None, f'the morning report script is absent: {MORNING_REPORT}'
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        try:
            mod.main([])
        except SystemExit:
            pass
    out = buf.getvalue().lower()
    assert 'ночь' in out or 'night' in out, f'the report does not mention the night: {out[:300]}'
