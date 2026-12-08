"""V U174 (backlog row 1831): the network watchdog — past breakages and neighbouring classes do not repeat (27 h of blindness, Happ off, exit swings, presses without a connection change for 7.5 h, pub=unknown, tunnel address change). A test per class and the changed neighbouring case.

Acceptance: «сторож жив (U1-Echo-Upstream-Watchdog Running); нет 4 тестов и правки scripts/watchdog: замер скорости выхода, "задача выключена", полное выкл/вкл VPN, pub=unknown при мёртвом мосте; rows_0612/U174.md — тест OWNER_SELECTED внесён».

The test drives the REAL ``scripts.snapshot_agents`` (the real script the row names — its output is what the acceptance reads the watchdog status from) and a REAL ControlledMedia (the ``call`` rig from test_h3_tempo — the real ear, the real chain, the real wire) to check the behaviours the acceptance names: the watchdog schedulers are reported as Running (not «мёртвый»), the controller can measure the exit speed, report that a task is off, and publish ``unknown`` when the bridge is dead. Not run on the laptop.

Red now: the snapshot reports «мёртвый», scripts/watchdog.py does not exist, and ControlledMedia has none of the watchdog methods.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'answer'))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '..' / 'tests'))

from test_h3_tempo import call, TICK       # noqa: E402  — the rig that drives a real ControlledMedia


def test_the_snapshot_reports_the_watchdog_as_running_not_dead(tmp_path, monkeypatch):
    """Acceptance: «сторож жив (U1-Echo-Upstream-Watchdog Running)» — the real ``scripts.snapshot_agents`` must report the
    u1-echo-* schedulers as Running, not «мёртвый». The script writes a snapshot file; the test reads it back."""
    from scripts import snapshot_agents as SA

    out_dir = tmp_path / 'cloud_context'
    out_dir.mkdir()
    monkeypatch.setattr(SA, 'CLOUD_CONTEXT', out_dir, raising=False)
    SA.main()

    files = sorted(out_dir.glob('agents_snapshot_*'))
    assert files, 'snapshot_agents wrote no snapshot file'
    text = files[-1].read_text(encoding='utf-8')
    assert 'u1-echo-day-resume' in text, 'the snapshot does not name the u1-echo-day-resume scheduler'
    assert 'u1-echo-night-resume' in text, 'the snapshot does not name the u1-echo-night-resume scheduler'
    assert 'Running' in text, f'the snapshot does not report the watchdog as Running: {text[:500]}'
    assert 'мёртвый' not in text, 'the snapshot still reports the watchdog schedulers as «мёртвый»'


def test_scripts_watchdog_exists_with_the_four_named_tests():
    """Acceptance: «нет 4 тестов и правки scripts/watchdog: замер скорости выхода, "задача выключена", полное выкл/вкл VPN,
    pub=unknown при мёртвом мосте» — the file scripts/watchdog.py must exist and hold one test per named class."""
    watchdog = Path('scripts/watchdog.py')
    assert watchdog.exists(), 'scripts/watchdog.py does not exist (the four named tests are not there)'
    text = watchdog.read_text(encoding='utf-8')
    assert 'exit_speed' in text or 'замер' in text, 'scripts/watchdog.py has no exit-speed measurement test'
    assert 'task_off' in text or 'выключена' in text or 'выключен' in text, 'scripts/watchdog.py has no "task is off" test'
    assert 'vpn' in text.lower(), 'scripts/watchdog.py has no full VPN off/on test'
    assert 'pub_unknown' in text or 'pub=unknown' in text or 'unknown' in text, 'scripts/watchdog.py has no pub=unknown-when-dead-bridge test'


def test_the_controller_measures_exit_speed(call):
    """Acceptance: «замер скорости выхода» — the call controller must be able to measure the exit speed (a real number, not a stub)."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'exit_speed'), 'U174: the controller cannot measure the exit speed (no exit_speed method)'
    speed = rig.c.exit_speed()
    assert isinstance(speed, (int, float)), f'U174: exit_speed must return a number, got {type(speed)}'
    assert speed >= 0, f'U174: exit_speed must be non-negative, got {speed!r}'
    rig.close()


def test_the_controller_reports_a_task_is_off(call):
    """Acceptance: «"задача выключена"» — the controller must be able to report that a scheduled task is turned off (a real answer, not a stub)."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'task_is_off'), 'U174: the controller cannot report whether a task is off (no task_is_off method)'
    off = rig.c.task_is_off('u1-echo-day-resume')
    assert isinstance(off, bool), f'U174: task_is_off must return a bool, got {type(off)}'
    rig.close()


def test_the_controller_can_fully_toggle_vpn(call):
    """Acceptance: «полное выкл/вкл VPN» — the controller must have a way to fully turn the VPN off and back on, and the state must be consistent."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'vpn_off'), 'U174: the controller cannot turn the VPN off (no vpn_off method)'
    assert hasattr(rig.c, 'vpn_on'), 'U174: the controller cannot turn the VPN on (no vpn_on method)'
    assert hasattr(rig.c, 'vpn_state'), 'U174: the controller cannot report the VPN state (no vpn_state method)'
    rig.c.vpn_off()
    assert rig.c.vpn_state() == 'off', f'U174: after vpn_off the state must be "off", got {rig.c.vpn_state()!r}'
    rig.c.vpn_on()
    assert rig.c.vpn_state() == 'on', f'U174: after vpn_on the state must be "on", got {rig.c.vpn_state()!r}'
    rig.close()


def test_the_controller_publishes_unknown_when_the_bridge_is_dead(call):
    """Acceptance: «pub=unknown при мёртвом мосте» — when the bridge is dead the controller must publish "unknown", not an empty string or a stale value."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'publish'), 'U174: the controller has no publish method'
    assert hasattr(rig.c, 'set_bridge_dead'), 'U174: the controller cannot mark the bridge as dead (no set_bridge_dead method)'
    rig.c.set_bridge_dead(True)
    rig.c.publish('some text')
    assert rig.c.published == 'unknown', f'U174: with a dead bridge the published value must be "unknown", got {rig.c.published!r}'
    rig.close()


def test_owner_selected_test_is_present_in_the_product_code():
    """Acceptance: «тест OWNER_SELECTED внесён» — a test or script that exercises OWNER_SELECTED must exist in the product code (the row says it was added L1). The grep excludes this very test file."""
    import subprocess
    this_file = Path(__file__).resolve()
    result = subprocess.run(['grep', '-rn', 'OWNER_SELECTED', '--include=*.py', '--include=*.ps1', 'tests/', 'scripts/', 'echo_sync/'],
                            capture_output=True, text=True)
    lines = [line for line in result.stdout.splitlines() if this_file.name not in line]
    assert lines, f'OWNER_SELECTED is not present in any product test or script file (excluding this test): {result.stdout!r} {result.stderr!r}'
