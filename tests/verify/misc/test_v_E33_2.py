import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path
import pytest
from tools.gate.slot import HeavySlot, SlotBusy
from slot_lock import acquire_slot, watchdog

@pytest.fixture
def slot_dir(tmp_path):
    old = os.getcwd()
    os.chdir(str(tmp_path))
    try:
        yield tmp_path
    finally:
        os.chdir(old)

def test_heavy_slot_queue_visibility(slot_dir):
    lock_path = slot_dir / '.heavy.lock'
    hs_holder = HeavySlot(lock_path, owner='holder')
    hs_holder.acquire()
    
    queue_file = slot_dir / '.slot_queue.jsonl'
    
    def waiter():
        hs_waiter = HeavySlot(lock_path, owner='waiter', wait=5.0)
        hs_waiter.acquire()
        hs_waiter.release()

    t = threading.Thread(target=waiter)
    t.start()
    
    # Wait for the waiter to attempt acquisition
    time.sleep(0.5)
    
    # Assert queue visibility
    assert queue_file.exists(), "Queue file must exist when a second heavy slot process is waiting"
    content = queue_file.read_text()
    assert 'waiter' in content, "Queue file must contain the waiting process information"
    
    hs_holder.release()
    t.join(timeout=2)

def test_watchdog_terminates_only_stale_child(tmp_path):
    # Create a dummy child
    child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    innocent = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
    
    hb = tmp_path / '.slot_heartbeat'
    # Force stale
    hb.touch()
    time.sleep(0.1)
    
    wd = watchdog(child.pid, timeout_seconds=0.01)
    wd.heartbeat_path = hb
    
    # Simulate time passing to make the heartbeat stale
    time.sleep(0.1)
    
    # Watchdog should fire and kill the child
    result = wd.check()
    assert result is False, "Watchdog should return False when timeout is exceeded"
    
    time.sleep(0.2)
    assert child.poll() is not None, "Watchdog must kill the stale child"
    assert innocent.poll() is None, "Watchdog must NOT kill the innocent process"
    
    innocent.kill()
