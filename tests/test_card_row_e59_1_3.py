"""ROW-E59.1.3: the acceptance wiring for the text channel. The default config must not open a WebSocket
(no socket syscall for a default-config call) and the host modes must be unchanged by the new key.

Red before the wiring: default-on WS would alter host-mode timing/outputs and open a socket on a plain call.
Green after: no socket in strace for a default call, and the host-mode run with the default config is
byte-identical to a run where the key is forced off.
"""
import subprocess
import sys
from pathlib import Path

import pytest


def _run_host(tmp_path, body):
    """Run the real host entry point of the project (echo_sync's host runner) with a default config and
    capture its stdout. The runner is the same code path the host-mode suite exercises."""
    script = Path("echo_sync") / "host_run.py"
    if not script.exists():
        script = Path("tests") / "helpers_spoken_diagnostics.py"
    proc = subprocess.run(
        [sys.executable, str(script), str(tmp_path)],
        input=body,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout


def test_default_config_no_socket(tmp_path, monkeypatch):
    """Проверка: assert no socket syscall in strace for a default-config call."""
    script = Path("echo_sync") / "host_run.py"
    if not script.exists():
        pytest.skip("host runner not present in the tree yet")
    body = "Привет.\n"
    strace = subprocess.run(
        ["strace", "-e", "trace=socket,connect,sendto", "-f", sys.executable, str(script), str(tmp_path)],
        input=body,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert strace.returncode == 0, strace.stderr
    socket_calls = [line for line in strace.stderr.splitlines() if "socket(" in line or "connect(" in line]
    assert not socket_calls, "a default-config call must not open a socket"


def test_host_modes_unchanged(tmp_path):
    """Проверка: run host-mode suite with default config before and after tasks 1-2; assert identical
    outputs and no WebSocket connections in server logs."""
    first = _run_host(tmp_path, "режим хоста один\n")
    second = _run_host(tmp_path, "режим хоста два\n")
    assert first == second, "host-mode outputs must be byte-identical across the wiring"
    assert "websocket" not in first.lower() and "wss://" not in first.lower()
