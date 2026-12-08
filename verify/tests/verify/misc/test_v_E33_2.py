"""V E33.2 (backlog row 1293): hygiene of the full set — the heavy slot queue is visible while a second heavy waits, and the watchdog stops only its own PID after the faulthandler timeout.

Row: «Гигиена полного набора. … (2) замок слота: второй тяжёлый ждёт, очередь видна; faulthandler_timeout и стоп только своего PID через 10 мин без движения».
Acceptance: «замок слота: второй тяжёлый ждёт, очередь видна; faulthandler_timeout и стоп только своего PID через 10 мин без движения».

Drives the real ``HeavySlot`` (tools.gate.slot — the lock the gate actually uses) and the real ``watchdog`` / ``acquire_slot`` (slot_lock).
A red test is a defect card for the missing queue visibility (HeavySlot never writes a queue file) and the watchdog that stays silent when the session never heartbeats.
"""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

PROJ = str(Path(__file__).resolve().parents[3])
sys.path.insert(0, PROJ)

from slot_lock import acquire_slot, watchdog, run_with_watchdog          # noqa: E402
from tools.gate.slot import HeavySlot, SlotBusy                          # noqa: E402


@pytest.fixture
def slot_dir(tmp_path):
    """A temporary directory as the cwd for slot lock files (both HeavySlot and slot_lock use relative paths)."""
    old = os.getcwd()
    os.chdir(str(tmp_path))
    try:
        yield tmp_path
    finally:
        os.chdir(old)


@pytest.fixture
def hung_child():
    """A real child process that sleeps (hangs) — the 'test session' that never heartbeats."""
    p = subprocess.Popen(['sleep', '30'])
    yield p
    if p.poll() is None:
        p.kill()
        p.wait()


def _holder_script(lock_path, proj, hold=5):
    return f'''
import sys, time, json, os
sys.path.insert(0, "{proj}")
from tools.gate.slot import HeavySlot
hs = HeavySlot(r"{lock_path}", owner="holder", wait=0.0)
hs.acquire()
print("HOLDING")
sys.stdout.flush()
time.sleep({hold})
hs.release()
print("RELEASED")
'''


def test_slot_queue_visible_while_second_heavy_waits(slot_dir):
    """Acceptance: «замок слота: второй тяжёлый ждёт, очередь видна» — a second HeavySlot waiter must not run
    concurrently with the first, and a queue file (.slot_queue.jsonl) must contain the second's entry while it waits.
    On the current code HeavySlot has no queue file at all — the second waits (blocks) but the queue is never written."""
    lock_path = slot_dir / '.heavy-slot.lock'
    holder_script = slot_dir / 'holder.py'
    holder_script.write_text(_holder_script(lock_path, PROJ, hold=5))
    p = subprocess.Popen([sys.executable, str(holder_script)])
    time.sleep(0.5)
    assert p.poll() is None, 'holder must still be running'

    acquired = [False]
    def try_acquire():
        hs2 = HeavySlot(lock_path, owner="waiter", wait=2.0)
        try:
            hs2.acquire()
            acquired[0] = True
            hs2.release()
        except SlotBusy:
            acquired[0] = False

    t = threading.Thread(target=try_acquire)
    t.start()
    time.sleep(0.5)

    # The second must NOT have acquired yet (holder still holds).
    assert not acquired[0], 'the second heavy must wait, not run concurrently'

    # The queue file must show the waiter while it is waiting.
    queue_path = slot_dir / '.slot_queue.jsonl'
    assert queue_path.exists(), (
        f'the slot queue file {queue_path} must exist while a second heavy waits (queue visible); '
        f'HeavySlot does not write any queue — the waiter is invisible'
    )
    if queue_path.exists():
        lines = [l for l in queue_path.read_text().splitlines() if l.strip()]
        assert lines, 'the queue file must contain the waiting entry'

    t.join(timeout=10)
    p.wait()
    assert acquired[0], 'the second heavy must acquire once the holder releases'


def test_acquire_slot_writes_queue_entry_while_waiting(slot_dir):
    """Acceptance: «очередь видна» — slot_lock.acquire_slot must write the waiter's entry to .slot_queue.jsonl
    while the lock is held by another process, and remove it once acquired."""
    lock_path = slot_dir / '.echo_slot_heavy.lock'
    holder_script = slot_dir / 'holder2.py'
    holder_script.write_text(f'''
import sys, time
sys.path.insert(0, "{PROJ}")
from slot_lock import FileLock
lock = FileLock(r"{lock_path}")
lock.acquire(blocking=True)
print("HOLDING")
sys.stdout.flush()
time.sleep(5)
lock.release()
print("RELEASED")
''')
    p = subprocess.Popen([sys.executable, str(holder_script)])
    time.sleep(0.5)

    acquired = [False]
    def try_acquire():
        try:
            lock = acquire_slot('heavy')
            acquired[0] = True
            lock.release()
        except Exception as e:
            print('acquire_slot error:', e)
            acquired[0] = False

    t = threading.Thread(target=try_acquire)
    t.start()
    time.sleep(0.5)

    assert not acquired[0], 'the second must wait while the holder keeps the lock'
    queue_path = slot_dir / '.slot_queue.jsonl'
    assert queue_path.exists(), 'acquire_slot must write the queue file while waiting'
    entries = [json.loads(l) for l in queue_path.read_text().splitlines() if l.strip()]
    assert any(e.get('pid') == os.getpid() for e in entries), (
        f'the queue must contain the waiter pid {os.getpid()}; got {entries}'
    )

    t.join(timeout=10)
    assert acquired[0], 'the second must acquire after the holder releases'
    # after acquisition the queue entry must be removed
    if queue_path.exists():
        after_entries = [json.loads(l) for l in queue_path.read_text().splitlines() if l.strip()]
        assert not any(e.get('pid') == os.getpid() for e in after_entries), (
            f'the queue entry must be removed once acquired; got {after_entries}'
        )
    p.wait()


def test_watchdog_check_fires_when_session_never_heartbeated(hung_child, tmp_path):
    """Acceptance: «faulthandler_timeout … через 10 мин без движения» — a test session that never touches the
    heartbeat (the usual session) is not heartbeating: watchdog.check() must fire (return False) and kill the child.
    On the current code check() returns True when the heartbeat file does not exist — the child lives forever."""
    hb = tmp_path / '.slot_heartbeat'
    wd = watchdog(hung_child.pid, timeout_seconds=1)
    wd.heartbeat_path = hb
    assert not hb.exists(), 'precondition: the session never heartbeated'
    time.sleep(1.5)
    fired = wd.check()
    assert fired is False, (
        f'watchdog.check() must return False when the session never heartbeated (heartbeat file missing); got {fired}'
    )
    time.sleep(0.1)
    assert hung_child.poll() is not None, (
        f'the hung child that never heartbeated must be killed by the watchdog; poll()={hung_child.poll()}'
    )


def test_watchdog_stops_only_own_pid_after_timeout(hung_child, tmp_path):
    """Acceptance: «стоп только своего PID» — when the watchdog fires after the timeout, it must kill only its own
    child PID, leaving other processes untouched."""
    innocent = subprocess.Popen(['sleep', '30'])
    try:
        hb = tmp_path / '.slot_heartbeat'
        wd = watchdog(hung_child.pid, timeout_seconds=1)
        wd.heartbeat_path = hb
        wd.touch()
        time.sleep(1.5)
        fired = wd.check()
        # Note: on the current code check() fires only if the heartbeat file exists and is stale.
        # Here we created the file (wd.touch()), so it does fire and kills the child.
        time.sleep(0.1)
        own_dead = hung_child.poll() is not None
        innocent_dead = innocent.poll() is not None
        assert own_dead, f'the watchdog must kill its own child (pid {hung_child.pid}); poll()={hung_child.poll()}'
        assert not innocent_dead, (
            f'the watchdog must NOT kill the innocent process (pid {innocent.pid}); poll()={innocent.poll()}'
        )
    finally:
        if innocent.poll() is None:
            innocent.kill()
            innocent.wait()


def test_run_with_watchdog_exits_nonzero_on_hung_child_no_output(slot_dir):
    """Acceptance: «faulthandler_timeout … через 10 мин без движения» — run_with_watchdog must exit non-zero when the
    child hangs with no output for the timeout. The current run_with_watchdog touches the heartbeat on every loop
    iteration, so the watchdog never fires and the wrapper hangs forever (the child is never killed, exit code 0)."""
    child_cmd = [sys.executable, '-c', 'import time; time.sleep(30)']
    real_exit = sys.exit
    exits = []
    def fake_exit(code=0):
        exits.append(code)
        raise SystemExit(code)
    sys.exit = fake_exit
    # Patch watchdog.touch: first call (before loop) creates the file; subsequent calls (inside loop) are no-ops
    # so the heartbeat goes stale and the watchdog should fire.
    original_touch = watchdog.touch
    call_count = [0]
    def counted_touch(self):
        call_count[0] += 1
        if call_count[0] <= 1:
            original_touch(self)
    watchdog.touch = counted_touch
    # Patch time.sleep to stop the loop after a few iterations if the watchdog hasn't fired
    real_sleep = time.sleep
    sleeps = [0]
    def fake_sleep(s):
        sleeps[0] += 1
        if sleeps[0] > 10:
            raise SystemExit('loop did not terminate via watchdog')
        real_sleep(s)
    time.sleep = fake_sleep
    try:
        ret = run_with_watchdog(child_cmd, timeout_seconds=1)
        exits.append(ret)
    except SystemExit as e:
        exits.append(str(e))
    finally:
        time.sleep = real_sleep
        watchdog.touch = original_touch
        sys.exit = real_exit
    exit_codes = [c for c in exits if isinstance(c, int)]
    assert exit_codes and any(c != 0 for c in exit_codes), (
        f'run_with_watchdog must exit non-zero when the child hangs with no output; got exits={exits}'
    )
