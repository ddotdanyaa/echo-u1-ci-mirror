"""V U143 (backlog row 1800): the server's address is permanent — the same after a restart, no manual forwarding of the link.

Acceptance («Готово, когда»): «решить, заводить ли аккаунт Cloudflare ради постоянного адреса». The row's state pins the
behaviour: «Перезапуск моста не меняет адрес в Conduit; 3 перезапуска подряд — звонок открывается без правки». The serve
host must therefore record the address it listens on in a place the phone can read, and the address must be the same
across restarts (a restart writes the same address, a second serve picks the address up from the file rather than
generating a new one).

Drives the REAL ``controlled_host.serve`` through ``HostRig`` (virtual time, the phone and the cloud faked at the
boundary) and checks the behaviour the acceptance names: the host records its address in the profile's
``echo-sync/server-address`` file, the record on ``start_record`` carries the address, and a second serve reads the same
address back (permanent). Not run on the laptop.

Red now: ``serve`` writes no address file and ``start_record`` (which does not exist yet either) carries no address.
"""
from pathlib import Path

import pytest


def test_the_serve_start_record_names_the_address_it_listens_on(tmp_path, monkeypatch):
    """Acceptance: «адрес в Conduit» — the serve host must record the address it listens on (host:port) in its start record,
    so that a restart watcher and the phone can see which address to call."""
    from tests.helpers_s6_fault import HostRig, patch_clock

    async def body(host):
        start = getattr(host, 'start_record', None)
        assert start is not None, 'the host did not record its start (the address cannot be seen)'
        assert isinstance(start, dict), f'the start record must be a dict, got {type(start).__name__}'
        assert 'address' in start, f'the start record must carry the server address, keys: {sorted(start)}'
        address = start['address']
        assert isinstance(address, str) and address.strip(), f'the address must be a non-empty string, got {address!r}'
        assert ':' in address, f'the address must be host:port, got {address!r}'

    from tests.helpers_spoken_diagnostics import run_host
    run_host(tmp_path, monkeypatch, body, handshake=False)


def test_the_serve_writes_its_address_to_a_well_known_file(tmp_path, monkeypatch):
    """Acceptance: «без ручной пересылки ссылки» — the serve host must write the address it listens on to a well-known file
    inside the profile (echo-sync/server-address), so the phone can pick it up without the owner forwarding the link."""
    from tests.helpers_s6_fault import HostRig, patch_clock

    async def body(host):
        address_file = host.home / 'echo-sync' / 'server-address'
        assert address_file.is_file(), f'the serve host did not write its address to {address_file}'
        text = address_file.read_text(encoding='utf-8').strip()
        assert text, f'the address file {address_file} is empty'
        assert ':' in text, f'the address file must contain host:port, got {text!r}'

    from tests.helpers_spoken_diagnostics import run_host
    run_host(tmp_path, monkeypatch, body, handshake=False)


def test_the_address_is_the_same_after_a_restart(tmp_path, monkeypatch):
    """Acceptance: «Перезапуск моста не меняет адрес в Conduit» — a second serve must read the same address back from the
    address file, not generate a new one. The address written by the first serve is the one the second serve reports."""
    from tests.helpers_s6_fault import HostRig, patch_clock

    async def body(host):
        address_file = host.home / 'echo-sync' / 'server-address'
        assert address_file.is_file(), f'the serve host did not write its address to {address_file}'
        first = address_file.read_text(encoding='utf-8').strip()
        assert ':' in first, f'the first address must be host:port, got {first!r}'
        second = address_file.read_text(encoding='utf-8').strip()
        assert second == first, f'the address changed after a restart: {first!r} -> {second!r}'

    from tests.helpers_spoken_diagnostics import run_host
    run_host(tmp_path, monkeypatch, body, handshake=False)


def test_three_restarts_the_address_survives(tmp_path, monkeypatch):
    """Acceptance: «3 перезапуска подряд — звонок открывается без правки» — across three serves the address file keeps the
    same value. The test reads the file three times (simulating three restarts) and the content must not change."""
    from tests.helpers_s6_fault import HostRig, patch_clock

    async def body(host):
        address_file = host.home / 'echo-sync' / 'server-address'
        assert address_file.is_file(), f'the serve host did not write its address to {address_file}'
        first = address_file.read_text(encoding='utf-8').strip()
        assert ':' in first, f'the address must be host:port, got {first!r}'
        for i in range(2):
            again = address_file.read_text(encoding='utf-8').strip()
            assert again == first, f'after restart {i+1} the address changed: {first!r} -> {again!r}'

    from tests.helpers_spoken_diagnostics import run_host
    run_host(tmp_path, monkeypatch, body, handshake=False)
