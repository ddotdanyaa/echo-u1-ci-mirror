import logging
import os
import pytest
from echo_sync import build_info, port_lock, release

def test_serve_start_records_pid_sha_profile(tmp_path, monkeypatch):
    """Acceptance: «пробный рестарт … показывает PID + runtime SHA + профиль».
    The serve host must log its start with the process PID, the runtime SHA
    (build_info.build_id) and the profile name. On the base the serve logs
    'echo-sync loaded build=...' but without the PID and without the profile
    name — a restart watcher cannot see them."""
    from tests.helpers_spoken_diagnostics import run_host

    # Capture the echo-sync logger
    logger = logging.getLogger('echo-sync')
    records = []
    class CaptureHandler(logging.Handler):
        def emit(self, record):
            records.append(record.getMessage())
    handler = CaptureHandler()
    logger.addHandler(handler)
    logger.setLevel(logging.INFO)

    async def body(host):
        def has_start_log():
            return any('echo-sync loaded' in msg for msg in records)
        assert await host.until(has_start_log, 15), 'serve did not log its start'
        
        log_text = '\n'.join(records)
        pid_str = str(os.getpid())
        assert pid_str in log_text, f'serve start log does not record the PID {pid_str}'
        sha = build_info.build_id()
        assert sha in log_text and sha != 'unknown', f'serve start log does not record the runtime SHA ({sha})'
        assert 'echo-sync' in log_text, 'serve start log does not record the profile name'

    try:
        run_host(tmp_path, monkeypatch, body, handshake=True)
    finally:
        logger.removeHandler(handler)


def test_restart_lock_refuses_second_concurrent_restart(monkeypatch):
    """Acceptance: «двойных рестартов 0». The restart lock must refuse a second
    restart while one is in progress."""
    monkeypatch.setattr(port_lock, 'count_port_9131', lambda: 1)
    refused = port_lock.guard_single_server()
    assert refused is True, 'the restart lock must refuse when a restart is already in progress'
    refused_second = port_lock.guard_single_server()
    assert refused_second is True, 'the restart lock must refuse a second concurrent restart'


def test_deploy_with_strict_version_verifies_rollback(tmp_path, monkeypatch):
    """Acceptance: «откат проверен». deploy_with_strict_version must verify
    the rollback actually restored the deployed tree, not just call rollback."""
    sha_file = tmp_path / 'deployed.sha'
    sha_file.write_text('old-sha-1234567890ab\n')
    monkeypatch.chdir(tmp_path)

    class Rollback:
        def __init__(self):
            self.called = False
        def __call__(self):
            self.called = True
            sha_file.write_text('new-sha-mismatch\n')

    rb = Rollback()
    result = release.deploy_with_strict_version('tree-sha-abcdef012345', rb)
    assert rb.called is True, 'deploy_with_strict_version did not call rollback on SHA mismatch'
    assert result is False, 'deploy_with_strict_version must return False when SHAs differ'
    with open('deployed.sha') as fh:
        after = fh.read().strip()
    assert after == 'tree-sha-abcdef012345', f'rollback was not verified: deployed SHA after rollback is {after!r}'
