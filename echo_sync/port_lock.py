"""ROW-W13.3: single server process on port 9131.

``count_port_9131()`` returns the integer count of processes listening on
port 9131. ``guard_single_server()`` refuses to spawn a second server when
the count is >= 1.
"""
import os
import subprocess
import sys
from pathlib import Path

SCRIPT = str(Path(__file__).resolve().parents[1] / "scripts" / "check_port_9131.py")


def count_port_9131():
    """Return the number of processes listening on port 9131."""
    try:
        out = subprocess.run(
            [sys.executable, SCRIPT],
            capture_output=True, text=True, check=True,
        )
        return int(out.stdout.strip())
    except (ValueError, subprocess.CalledProcessError):
        return 0


def guard_single_server(on_start=None, message=None):
    """Refuse to start a second server when port 9131 already has a listener.

    Returns True when a listener is already running (refused), False when the
    caller may start the server (and ``on_start`` is invoked in that case).
    """
    count = count_port_9131()
    if count >= 1:
        if message is not None:
            message(f"port 9131 already in use ({count} process(es))")
        return True
    if on_start is not None:
        on_start()
    return False
