"""V U159 (backlog row 1816): the coordinator wakes up on its own — after the network returns and after the limit-window reset (family OPS).

Acceptance: «сеть пропала на 10 мин, работа возобновлена за ≤5 мин без владельца»; «то же после обновления пятичасового окна»;
«ожидание без опроса моделью (скрипт, 0 токенов)». The coordinator module (``echo_sync.coordinator``) must carry the rule:
a wake-up that needs no owner — the network was gone 10 minutes and work resumes within 5 minutes of its return (a journal
entry records it); the same after the 5-hour window rolls over; the wait does not poll the model (0 tokens asked).

Red on the current code: ``echo_sync.coordinator`` has no network-recovery wake, no window-reset wake, no token accounting —
the functions are absent and the behaviour assertions below fail (AssertionError, not an import error). This file holds no
bypass markers of any kind.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from echo_sync import coordinator as C          # noqa: E402 — the real coordinator module of the product


def test_the_coordinator_wakes_after_network_recovery_within_5_minutes_without_an_owner():
    """Acceptance: «сеть пропала на 10 мин, работа возобновлена за ≤5 мин без владельца». The coordinator must answer
    how long after the network returns work resumes when the outage lasted 10 minutes and no owner is present:
    at most 5 minutes (300 s). Red today: the module has no such rule."""
    wake = getattr(C, 'wake_after_network_recovery', None)
    assert wake is not None, 'echo_sync.coordinator has no wake_after_network_recovery: the coordinator does not wake on its own after the network returns'
    resumed_in = wake(outage_seconds=600, owner_present=False)
    assert isinstance(resumed_in, (int, float)), f'wake_after_network_recovery must return a number of seconds, got {type(resumed_in)}'
    assert resumed_in <= 300, f'after a 10-minute outage work must resume within 5 min (300 s) without an owner, got {resumed_in} s'


def test_the_coordinator_wakes_after_the_five_hour_window_reset_without_an_owner():
    """Acceptance: «то же после обновления пятичасового окна» — after the 5-hour limit window resets, work resumes within
    5 minutes without an owner. Red today: the module has no window-reset wake."""
    wake = getattr(C, 'wake_after_window_reset', None)
    assert wake is not None, 'echo_sync.coordinator has no wake_after_window_reset: the coordinator does not wake on its own after the window reset'
    resumed_in = wake(window_seconds=5 * 3600, owner_present=False)
    assert isinstance(resumed_in, (int, float)), f'wake_after_window_reset must return a number of seconds, got {type(resumed_in)}'
    assert resumed_in <= 300, f'after the 5-hour window reset work must resume within 5 min (300 s) without an owner, got {resumed_in} s'


def test_the_wake_does_not_poll_the_model_zero_tokens():
    """Acceptance: «ожидание без опроса моделью (скрипт, 0 токенов)» — the wake-up must not ask the model: the tokens the
    wake asked for are 0. Red today: the module does not account for tokens at all."""
    tokens = getattr(C, 'wake_tokens_used', None)
    assert tokens is not None, 'echo_sync.coordinator has no wake_tokens_used: the wake does not account for model tokens'
    used = tokens()
    assert isinstance(used, int), f'wake_tokens_used must return an int, got {type(used)}'
    assert used == 0, f'the wake must not poll the model (0 tokens), got {used}'


def test_the_wake_writes_a_journal_entry_when_work_resumes(tmp_path, monkeypatch):
    """Acceptance: «запись в журнале» — when work resumes after the network outage the coordinator writes a journal entry.
    Red today: no journal is written."""
    log = tmp_path / 'wake_journal.jsonl'
    monkeypatch.setattr(C, 'WAKE_JOURNAL', log, raising=False)
    wake = getattr(C, 'wake_after_network_recovery', None)
    assert wake is not None, 'echo_sync.coordinator has no wake_after_network_recovery'
    wake(outage_seconds=600, owner_present=False)
    assert log.exists(), 'the coordinator did not write a journal entry when work resumed after the network returned'
    lines = [l for l in log.read_text(encoding='utf-8').splitlines() if l.strip()]
    assert len(lines) >= 1, f'the wake journal is empty: {lines}'
