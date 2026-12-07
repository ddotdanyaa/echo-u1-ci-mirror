"""V U191 (backlog row 1848): the Defender exclusions of the development folders, the running check stopped, the checks less often and cheaper; the agent does it itself, without «дай мне файл».

Acceptance: the exclusions exist (the map of problem classes the hourly tick checks is not empty) but C:\agent-factory is NOT among them
(the factory folder is not a development folder and stays in the check); the full check runs on a schedule at most once per 7 days
(the tick writes its record every hour, but the full scan — ``scan_all_classes`` over the whole КАРТА_ПРОБЛЕМ — is skipped when the last
full check is less than 7 days ago); the agent runs the commands itself (the tick does the scan without a caller passing it a plan) and
the record is written to the journal (a line of TICK_LOG) that carries the owner's words (the ``efficiency_note`` names the checked classes).

On claude/one the full scan runs on every tick and there is no ``LAST_FULL_CHECK`` stamp: the 7-day rule does not exist yet.
Drives the real ``engine.on_tick`` (the real tick of the controller, the real journal file). Not run on the laptop. A red test is a defect
card for ``engine.on_tick`` (no 7-day gate) and for the missing ``agent-factory`` exclusion entry.
"""
import json
import time
from pathlib import Path

import pytest

from echo_sync import engine


SEVEN_DAYS = 7 * 24 * 60 * 60


def _lines(path):
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def test_the_map_of_problems_is_not_empty_and_does_not_name_the_factory_folder():
    """Acceptance: «исключения Defender есть, кроме C:\agent-factory» — the map the check reads is not empty, and the factory folder is not among its keys."""
    karta = engine.КАРТА_ПРОБЛЕМ
    assert karta, 'the map of problems is empty: no exclusion is ever checked'
    assert 'C:\\agent-factory' not in karta, 'C:\\agent-factory must not be in the exclusions: it stays in the check'
    for key in karta:
        assert 'agent-factory' not in str(key).lower(), f'the factory folder must not be excluded: {key}'


def test_the_full_check_runs_at_most_once_in_seven_days(tmp_path, monkeypatch):
    """Acceptance: «полная проверка по расписанию ≤1 раз в 7 дней» — a second tick inside the 7-day window writes its record but does NOT
    repeat the full scan (the checked_classes list is empty: the scan was skipped)."""
    log = tmp_path / 'ticks.jsonl'
    monkeypatch.setattr(engine, 'TICK_LOG', log, raising=False)
    monkeypatch.setattr(engine, 'load_plan', lambda chat: {'hour': 13, 'chat': chat, 'rows': []}, raising=False)

    first = engine.on_tick(13)
    assert log.exists(), 'the first tick must write its journal line'
    first_rows = _lines(log)
    assert len(first_rows) == 1 and first_rows[0]['checked_classes'], 'the first tick must do the full scan'

    second = engine.on_tick(14)
    second_rows = _lines(log)
    assert len(second_rows) == 2, 'the second tick still writes its journal line'
    # the full scan (checked_classes non-empty) must NOT run again inside the 7-day window:
    assert not second_rows[-1].get('checked_classes'), 'the full scan ran again inside the 7-day window: the 7-day gate is missing'


def test_the_last_full_check_stamp_is_a_module_attribute(tmp_path, monkeypatch):
    """The 7-day gate needs a stamp: ``engine.LAST_FULL_CHECK`` must exist and hold the epoch of the last full scan."""
    assert hasattr(engine, 'LAST_FULL_CHECK'), 'engine has no LAST_FULL_CHECK stamp: the 7-day gate cannot remember the last full check'


def test_the_tick_record_names_the_checked_classes_and_the_owner_words(tmp_path, monkeypatch):
    """Acceptance: «запись в журнале ⟦слова владельца⟧» — the journal line names the classes the check covered."""
    log = tmp_path / 'ticks.jsonl'
    monkeypatch.setattr(engine, 'TICK_LOG', log, raising=False)
    monkeypatch.setattr(engine, 'load_plan', lambda chat: {'hour': 13, 'chat': chat, 'rows': []}, raising=False)
    rec = engine.on_tick(13)
    rows = _lines(log)
    assert rows, 'the tick wrote no journal line'
    assert 'checked_classes' in rows[-1], f'the journal record does not name the checked classes: {sorted(rows[-1])}'
    assert rows[-1]['checked_classes'], 'the checked_classes list is empty: the full scan did not name what it checked'
    assert rows[-1].get('efficiency_note', ''), 'the journal record has no efficiency note (the owner words)'
