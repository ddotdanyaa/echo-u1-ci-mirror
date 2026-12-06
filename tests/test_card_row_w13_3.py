"""ROW-W13.3: single server process on port 9131.

The count script prints exactly one integer (the number of processes listening
on port 9131). The pre-start guard refuses to spawn a second server when the
count is >= 1.

The project code under test is ``echo_sync.port_lock`` (new module the code
edit will create): ``count_port_9131()`` returns the integer count and
``guard_single_server()`` raises/ refuses when a listener is already running.
"""
import os
import socket
import subprocess
import sys
import threading

import pytest


@pytest.fixture
def free_listener():
    """One real listener on 9131 for the duration of a test, then closed."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("127.0.0.1", 9131))
    sock.listen(1)
    yield sock
    sock.close()


def _import_port_lock():
    import importlib
    import echo_sync.port_lock as pl
    importlib.reload(pl)
    return pl


def test_port_9131_count_is_one_and_second_launch_refused(free_listener, tmp_path, monkeypatch):
    pl = _import_port_lock()

    # 1. The count script prints exactly one integer: the number of listeners on 9131.
    count = pl.count_port_9131()
    assert isinstance(count, int)
    assert count == 1

    # The script form (subprocess) also prints a bare number, not a process list.
    script = pl.SCRIPT  # path to scripts/check_port_9131.sh (or .py)
    out = subprocess.run([sys.executable, script] if script.endswith(".py") else [script],
                         capture_output=True, text=True)
    assert out.stdout.strip() == "1"

    # 2. The pre-start guard refuses a second launch while a listener exists.
    started = []

    def fake_spawn():
        started.append(True)

    refused = pl.guard_single_server(on_start=fake_spawn)
    assert refused is True
    assert started == []

    # 3. With no listener the guard lets the server start.
    free_listener.close()
    refused = pl.guard_single_server(on_start=fake_spawn)
    assert refused is False
    assert started == [True]
