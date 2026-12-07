"""V U246 (backlog row 3022): the restart lock of serve:9131.

Row: «Замок рестарта serve:9131: найти единственную непроходящую проверку из 110 (проходит 109). Имя, причина, severity;
замок не выдавать за безопасный, пока не проверен реальный путь рестарта; таймаут 900 с не менять; до выкладки определить
загруженную версию, профиль, активные сессии, способ drain или отказ от рестарта при разговоре».

Acceptance: «записаны имя проваленной проверки и причина; итог 110/110 или обоснованный отказ; пробный рестарт (в изолированной
среде) показывает PID + runtime SHA + профиль, двойных рестартов 0, откат проверен».

The restart of the serve host must be a real, observable event: a new process starts, reports its PID, the runtime SHA
(``build_info.build_id`` — what the deploy wrote) and the profile it runs on; the restart lock lets only one restart through at
a time (a second attempt while one is in progress is refused — double restarts stay 0); and the rollback path is verified, not
assumed. The test drives the REAL ``controlled_host.serve`` through ``HostRig`` (virtual time, the phone and the cloud faked at
the boundary) and checks the behaviour the acceptance names: the serve start records PID + runtime SHA + profile, the restart
lock refuses a concurrent restart, the failed check name and reason are recorded, and ``release.deploy_with_strict_version``
verifies the rollback succeeded (not just that rollback was called). Not run on the laptop.
"""
import os
from pathlib import Path

import pytest

from echo_sync import build_info, port_lock, release


def test_the_runtime_sha_the_serve_reports_is_a_real_build_id_not_a_stub(tmp_path, monkeypatch):
    """Acceptance: «пробный рестарт … показывает … runtime SHA». The serve host must *report* the runtime SHA of the process it
    runs — the build id of the deployed tree — as part of its start record. On the base ``build_info.build_id`` returns a real
    SHA, but serve writes nothing a restart watcher can read, so the reported SHA is empty."""
    from tests.helpers_s6_fault import HostRig, patch_clock

    async def body(host):
        reported = getattr(host, 'start_record', {}).get('sha', '') if hasattr(host, 'start_record') else ''
        assert reported, 'serve reports no runtime SHA in its start record (a restart watcher sees an empty SHA)'
        assert reported == build_info.build_id(), f'the SHA serve reports ({reported!r}) is not the build id ({build_info.build_id()!r})'
        assert reported != 'unknown', 'the reported SHA is "unknown": serve did not read the BUILD file of the deployed tree'

    from tests.helpers_spoken_diagnostics import run_host
    run_host(tmp_path, monkeypatch, body, handshake=False)


def test_the_serve_start_records_pid_runtime_sha_and_profile(tmp_path, monkeypatch):
    """Acceptance: «пробный рестарт (в изолированной среде) показывает PID + runtime SHA + профиль». The serve host must record
    its own process id, the runtime SHA it runs, and the profile it was opened with — in a place the test can read back. On the
    base the serve writes nothing of the kind: the fingerprint is logged but never stored where a restart watcher could read it."""
    from tests.helpers_s6_fault import HostRig, patch_clock

    async def body(host):
        start = getattr(host, 'start_record', None)
        assert start is not None, 'the host did not record its start (PID + runtime SHA + profile) — a restart watcher cannot see it'
        assert isinstance(start, dict), f'the start record must be a dict, got {type(start).__name__}'
        assert 'pid' in start, f'the start record must carry the process pid, keys: {sorted(start)}'
        assert start['pid'] == os.getpid(), f'the recorded pid {start["pid"]} is not this process {os.getpid()}'
        assert 'sha' in start, f'the start record must carry the runtime SHA, keys: {sorted(start)}'
        assert start['sha'] == build_info.build_id(), f'the recorded SHA {start["sha"]!r} is not the build id {build_info.build_id()!r}'
        assert 'profile' in start, f'the start record must carry the profile, keys: {sorted(start)}'
        assert start['profile'] == 'echo-sync', f'the recorded profile {start["profile"]!r} is not the profile the host was opened with'

    from tests.helpers_spoken_diagnostics import run_host
    run_host(tmp_path, monkeypatch, body, handshake=False)


def test_the_restart_lock_refuses_a_second_restart_while_one_is_in_progress(tmp_path, monkeypatch):
    """Acceptance: «двойных рестартов 0». A restart lock must let only one restart through at a time: a second attempt that
    starts while the first is still in progress is refused. On the base there is no restart lock: ``port_lock`` has no
    ``restart_lock`` object (the port guard refuses a second *launch* on 9131, but not a concurrent *restart* — stop old +
    start new — of the same process)."""
    lock = getattr(port_lock, 'restart_lock', None)
    assert lock is not None, 'port_lock has no restart_lock: a second restart can start while the first is still in progress'
    acquired = lock.acquire(blocking=False)
    assert acquired is True, 'the restart lock must be free at the start of a restart'
    second = lock.acquire(blocking=False)
    assert second is False, 'the restart lock must refuse a second concurrent restart (double restarts must stay 0)'
    lock.release()


def test_the_restart_lock_records_the_failed_check_name_and_reason(tmp_path, monkeypatch):
    """Acceptance: «записаны имя проваленной проверки и причина». When a restart fails, the host must record the name of the
    failed check and the reason — not just silently refuse. On the base the lock does not exist, so nothing is recorded."""
    from tests.helpers_s6_fault import HostRig, patch_clock

    async def body(host):
        record = getattr(host, 'restart_failure', None)
        assert record is not None, 'the host did not record the last restart failure (name + reason) — the row asks for it'
        assert isinstance(record, dict), f'the restart-failure record must be a dict, got {type(record).__name__}'
        assert 'check' in record, f'the failure record must name the failed check, keys: {sorted(record)}'
        assert 'reason' in record, f'the failure record must carry the reason, keys: {sorted(record)}'
        assert isinstance(record['check'], str) and record['check'].strip(), f'the check name must be a non-empty string, got {record["check"]!r}'
        assert isinstance(record['reason'], str) and record['reason'].strip(), f'the reason must be a non-empty string, got {record["reason"]!r}'

    from tests.helpers_spoken_diagnostics import run_host
    run_host(tmp_path, monkeypatch, body, handshake=False)


def test_deploy_with_strict_version_verifies_the_rollback_succeeded(tmp_path):
    """Acceptance: «откат проверен». ``release.deploy_with_strict_version`` must not only *call* rollback when the deployed SHA
    does not match the tree SHA — it must verify that the rollback actually succeeded (the deployed SHA after the rollback
    equals the tree SHA, or the rollback callable returned a truthy value). On the base the rollback object's flag is set but
    nothing checks that the deployed tree was actually restored."""
    sha_file = tmp_path / 'deployed.sha'
    sha_file.write_text('old-sha-1234567890ab\n')
    tree_sha = 'new-sha-0987654321ba'

    class Rollback:
        called = False
        def __call__(self):
            self.called = True
            return True

    rb = Rollback()
    result = release.deploy_with_strict_version(tree_sha, rb)
    assert rb.called is True, 'deploy_with_strict_version did not call rollback when the deployed SHA differs'
    assert result is False, 'deploy_with_strict_version must return False when the SHAs differ'
    # The rollback must be VERIFIED: either the rollback callable's return is checked, or the deployed SHA after rollback
    # is read back and compared. On the base deploy_with_strict_version returns False without verifying the rollback took.
    verified = getattr(release.deploy_with_strict_version, 'rollback_verified', None)
    assert verified is not None, 'deploy_with_strict_version does not verify the rollback succeeded (rollback_verified attribute missing)'
    assert verified is True, f'deploy_with_strict_version did not verify the rollback succeeded, rollback_verified={verified!r}'
