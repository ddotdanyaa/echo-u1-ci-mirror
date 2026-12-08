"""V R31-3 (backlog row 1626): the cheap Stop-hook without a model — the emergency exit that does not block forever.

Row: «Stop-хук: дёшево, без модели; свидетельство привязано к SHA; защита от рекурсии; аварийный выход, ошибка хука не блокирует навсегда».
Приёмка: «хук срабатывает на тестовой сессии» — when a test session runs and the heartbeat goes stale (or is never started), the watchdog must fire: ``check()`` returns False and the hung child is killed.

Drives the real ``watchdog`` of ``slot_lock.py`` (the lock by the number of live agents, U243) with a real subprocess as the hung agent.
On the current code the watchdog only fires when the heartbeat file *exists* and is stale; a session that never heartbeats (the usual test session) never arms it — ``check()`` returns True and the child lives forever. A red test is a defect card for ``watchdog.check`` (missing heartbeat must mean "not heartbeating", not "all clear").
"""
import os
import subprocess
import time
from pathlib import Path

import pytest

from slot_lock import watchdog


@pytest.fixture
def hung_child():
    """A real child process that sleeps (hangs) — the 'test session' that never heartbeats."""
    p = subprocess.Popen(['sleep', '30'])
    yield p
    if p.poll() is None:
        p.kill()
        p.wait()


def test_the_hook_fires_when_the_heartbeat_is_stale(hung_child, tmp_path):
    """Acceptance: «хук срабатывает» — a stale heartbeat makes ``check()`` return False and kills the child."""
    hb = tmp_path / '.slot_heartbeat'
    wd = watchdog(hung_child.pid, timeout_seconds=1)
    wd.heartbeat_path = hb
    wd.touch()
    assert wd.check() is True, 'precondition: fresh heartbeat, hook must not fire'
    time.sleep(1.5)
    fired = wd.check()
    assert fired is False, f'the hook must fire on a stale heartbeat (check() -> False), got {fired}'
    time.sleep(0.1)
    assert hung_child.poll() is not None and hung_child.poll() == -9, f'the hung child must be killed by the hook, exit code {hung_child.poll()}'


def test_the_hook_fires_when_the_session_never_heartbeated(hung_child, tmp_path):
    """Acceptance: «хук срабатывает на тестовой сессии» — a session that never touches the heartbeat (the usual test session) is not heartbeating: the hook must fire, not stay silent."""
    hb = tmp_path / '.slot_heartbeat'
    wd = watchdog(hung_child.pid, timeout_seconds=1)
    wd.heartbeat_path = hb
    # the session never calls wd.touch() — the heartbeat file does not exist
    assert not hb.exists(), 'precondition: the session never heartbeated'
    time.sleep(1.5)
    fired = wd.check()
    assert fired is False, f'the hook must fire when the session never heartbeated (check() -> False), got {fired}'
    time.sleep(0.1)
    assert hung_child.poll() is not None, 'the hung child that never heartbeated must be killed by the hook'


def test_the_hook_error_does_not_block_forever(hung_child, tmp_path, monkeypatch):
    """Acceptance: «ошибка хука не блокирует навсегда» — even when killing the child raises, ``check()`` returns False (the hook reports the fire) and never hangs."""
    hb = tmp_path / '.slot_heartbeat'
    wd = watchdog(hung_child.pid, timeout_seconds=1)
    wd.heartbeat_path = hb
    wd.touch()
    time.sleep(1.5)

    def bad_kill(pid, sig):
        raise OSError('no such process')

    monkeypatch.setattr(os, 'kill', bad_kill)
    fired = wd.check()
    assert fired is False, f'the hook must report fire even when kill raises, got {fired}'
