import os
import sys
import time
import json
import fcntl
import subprocess
from pathlib import Path

class FileLock:
    def __init__(self, lock_file):
        self.lock_file = Path(lock_file)
        self.fd = None

    def acquire(self, blocking=True):
        self.lock_file.parent.mkdir(parents=True, exist_ok=True)
        self.fd = open(self.lock_file, 'w')
        try:
            fcntl.flock(self.fd, fcntl.LOCK_EX | (0 if blocking else fcntl.LOCK_NB))
            return True
        except (BlockingIOError, OSError):
            self.fd.close()
            self.fd = None
            return False

    def release(self):
        if self.fd:
            try:
                fcntl.flock(self.fd, fcntl.LOCK_UN)
                self.fd.close()
            except Exception:
                pass
            self.fd = None

def acquire_slot(name="heavy"):
    lock_path = Path(f".echo_slot_{name}.lock")
    queue_path = Path(".slot_queue.jsonl")
    pid = os.getpid()
    
    lock = FileLock(lock_path)
    if lock.acquire(blocking=False):
        return lock

    # Wait in queue
    entry = {"pid": pid, "time": time.time()}
    queue_path.parent.mkdir(parents=True, exist_ok=True)
    with open(queue_path, "a") as f:
        f.write(json.dumps(entry) + "\n")
    
    try:
        while not lock.acquire(blocking=False):
            time.sleep(0.1)
    finally:
        # Remove from queue
        if queue_path.exists():
            lines = queue_path.read_text().splitlines()
            new_lines = []
            removed = False
            for line in lines:
                try:
                    data = json.loads(line)
                    if not removed and data.get("pid") == pid:
                        removed = True
                        continue
                except Exception:
                    pass
                new_lines.append(line)
            if new_lines:
                queue_path.write_text("\n".join(new_lines) + "\n")
            else:
                queue_path.unlink(missing_ok=True)
    return lock

class watchdog:
    def __init__(self, child_pid, timeout_seconds=600):
        self.child_pid = child_pid
        self.timeout_seconds = timeout_seconds
        self.heartbeat_path = Path(".slot_heartbeat")

    def touch(self):
        self.heartbeat_path.touch()

    def check(self):
        if self.heartbeat_path.exists():
            if time.time() - self.heartbeat_path.stat().st_mtime > self.timeout_seconds:
                try:
                    os.kill(self.child_pid, 9)
                except Exception:
                    pass
                return False
        return True

def run_with_watchdog(cmd, timeout_seconds=600):
    p = subprocess.Popen(cmd)
    wd = watchdog(p.pid, timeout_seconds)
    wd.touch()
    while p.poll() is None:
        time.sleep(0.5)
        if not wd.check():
            sys.exit(1)
        # Check if output or progress happens
        wd.touch()
    return p.returncode
