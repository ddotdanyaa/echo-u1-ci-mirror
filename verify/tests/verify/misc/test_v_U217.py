"""V U217 (backlog row 1874): pytest on the laptop is forbidden outright — everything runs in the cloud only (CI and cloud chats, results in ci/results). Replaces «locally/lt.sh» in U198 and the «narrow run on the laptop» rule in CLAUDE.md.

Acceptance (coordinator decision П2): pytest on the laptop is forbidden outright; checks 1–3 stay without pytest (ast, import); lt.sh is removed; runs happen in the cloud. The local test runner ``tools/run_tests.py`` must refuse to run when the process is not in the cloud — an env marker the cloud sets (``ECHO_CLOUD_RUN``) and nothing else.

Drives the real ``tools.run_tests`` (the host: ``main`` reads the env, ``result_counts`` is untouched). Not run on the laptop. A red test is a defect card for the missing guard: ``run_tests`` happily runs locally today.
"""
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

CLOUD_ENV = 'ECHO_CLOUD_RUN'      # the env marker the cloud sets (ci/results); absent on a laptop


def test_the_local_runner_module_has_a_cloud_only_guard():
    """Acceptance: «pytest на ноутбуке запрещён совсем» — the local runner ``tools.run_tests`` must expose a
    ``refuse_on_laptop`` callable that raises when the cloud marker is absent (the laptop)."""
    from tools import run_tests as RT
    assert hasattr(RT, 'refuse_on_laptop'), 'tools.run_tests must have a refuse_on_laptop guard (the row forbids local pytest)'
    guard = RT.refuse_on_laptop
    assert callable(guard), f'refuse_on_laptop must be callable, got {type(guard)}'


def test_the_guard_raises_when_the_cloud_marker_is_absent(monkeypatch):
    """Acceptance: on the laptop (no ``ECHO_CLOUD_RUN``) the guard must refuse — SystemExit or RuntimeError, not a silent pass."""
    from tools import run_tests as RT
    assert hasattr(RT, 'refuse_on_laptop'), 'tools.run_tests must have a refuse_on_laptop guard'
    monkeypatch.delenv(CLOUD_ENV, raising=False)
    with pytest.raises((SystemExit, RuntimeError)) as exc:
        RT.refuse_on_laptop()
    text = str(exc.value).lower()
    assert 'cloud' in text or 'laptop' in text or 'forbidden' in text or 'запрещ' in text, \
        f'the refusal must say why (cloud/laptop/forbidden), got: {exc.value!r}'


def test_the_guard_passes_when_the_cloud_marker_is_present(monkeypatch):
    """Acceptance: in the cloud (``ECHO_CLOUD_RUN`` set) the guard does not refuse."""
    from tools import run_tests as RT
    assert hasattr(RT, 'refuse_on_laptop'), 'tools.run_tests must have a refuse_on_laptop guard'
    monkeypatch.setenv(CLOUD_ENV, '1')
    RT.refuse_on_laptop()   # must not raise


def test_main_calls_the_guard_before_running(monkeypatch):
    """Acceptance: ``main`` refuses on the laptop before it discovers any test — the guard is called first (a probe name, not the real suite)."""
    from tools import run_tests as RT
    assert hasattr(RT, 'refuse_on_laptop'), 'tools.run_tests must have a refuse_on_laptop guard'
    called = []
    def spy():
        called.append(True)
        if os.environ.get(CLOUD_ENV) != '1':
            raise SystemExit('cloud only')
    monkeypatch.setattr(RT, 'refuse_on_laptop', spy)
    monkeypatch.delenv(CLOUD_ENV, raising=False)
    monkeypatch.setattr(sys, 'argv', ['run_tests.py', '--name', 'guard_probe'])
    with pytest.raises(SystemExit):
        RT.main()
    assert called, 'main() must call refuse_on_laptop before running any test'
