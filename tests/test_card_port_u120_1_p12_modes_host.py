# Перенос U120: тесты из tests/test_p12_modes_host.py (коммит 2af12891 старой линии factory/night-20261119, 21.11); старые тесты файла не дублируются.
"""P12 modes/host: the real controlled_host.serve (HostRig) proves U34, U78, U120 and the websockets dependency (E59.1)."""

import json

import re

import time

from pathlib import Path

from echo_sync import build_info, controlled_host, degradation, ws_transport

from echo_sync.controlled_host import ControlledMedia

from helpers_spoken_diagnostics import run_host

from tools import deploy as dp

ROOT = Path(__file__).resolve().parents[1]

def profile(host, **values):
    folder = Path(host.home) / 'materials'
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'echo_settings.json').write_text(json.dumps(values), encoding='utf-8')

def spy_controller(monkeypatch):
    """The real ControlledMedia, recording what it held the moment it was built (before serve touches the object)."""
    built = []

    class Spy(ControlledMedia):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            built.append({'kwargs': k, 'stale': self.stale_return_guard, 'order': self.order_guard, 'self': self})
    monkeypatch.setattr(controlled_host, 'ControlledMedia', Spy)
    return built

def test_u120_a_build_with_no_name_is_not_ready(tmp_path, monkeypatch):
    degradation.reset()
    monkeypatch.setattr(build_info, 'build_id', lambda root=None: 'unknown')

    async def body(host):
        await host.handshake()
        assert 'недоступно: host.build — unknown' in host.logger.text()
    run_host(tmp_path, monkeypatch, body, handshake=False)
    degradation.reset()

def test_u120_a_named_build_adds_no_line(tmp_path, monkeypatch):
    degradation.reset()
    monkeypatch.setattr(build_info, 'build_id', lambda root=None: 'abc123def456')

    async def body(host):
        await host.handshake()
        assert 'host.build' not in host.logger.text()
    run_host(tmp_path, monkeypatch, body, handshake=False)
    degradation.reset()

def test_u120_deploy_then_rollback_dry_run_in_a_temp_target_names_the_sha_and_the_time(tmp_path):
    """No live server: a temporary target. The release names itself with build_info, the rollback returns the previous one, both are timed."""
    src = tmp_path / 'src'
    (src / 'echo_sync').mkdir(parents=True)
    (src / 'echo_sync' / '__init__.py').write_text('x = 1\n', encoding='utf-8')
    target = tmp_path / 'srv'
    (target / 'profile' / 'materials').mkdir(parents=True)
    (target / 'profile' / 'materials' / 'qa.json').write_text('[]', encoding='utf-8')
    first = dp.deploy(src, target, sha='aaaaaaaaaaaa')
    (src / 'echo_sync' / '__init__.py').write_text('x = 2\n', encoding='utf-8')
    second = dp.deploy(src, target, sha='bbbbbbbbbbbb')
    assert build_info.build_id(target / 'releases' / second['release'] / 'echo_sync') == 'bbbbbbbbbbbb'
    began = time.perf_counter()
    back = dp.rollback(target)
    assert back['sha'] == 'aaaaaaaaaaaa' and back['release'] == first['release']
    assert build_info.build_id(target / 'releases' / back['release'] / 'echo_sync') == 'aaaaaaaaaaaa'
    assert back['duration_s'] >= 0 and time.perf_counter() - began < 30, 'the rollback time is named and bounded'
    assert not dp.verify(target, back['release'])
