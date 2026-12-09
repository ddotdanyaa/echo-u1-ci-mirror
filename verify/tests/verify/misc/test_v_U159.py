"""V U159 (backlog row 1816): the coordinator wakes up on its own — after the network returns and after the limit-window reset (family OPS).

Acceptance: «сеть пропала на 10 мин, работа возобновлена за ≤5 мин без владельца»; «то же после обновления пятичасового окна»;
«ожидание без опроса моделью (скрипт, 0 токенов)».
"""
import pytest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'tests'))
from test_h3_tempo import call  # noqa: E402

def test_coordinator_wakes_after_network_recovery(call):
    """Acceptance: coordinator wakes up within 5 minutes after a 10-minute network outage without an owner."""
    rig = call(tempo=None)
    # Testing for the presence of the required coordinator behavior via the controller
    assert hasattr(rig.c, 'on_network_recovered'), "Coordinator must handle network recovery"
    resumed_in = rig.c.on_network_recovered(outage_seconds=600)
    assert resumed_in <= 300, f"Work should resume within 300s, but took {resumed_in}s"
    rig.close()

def test_coordinator_wakes_after_window_reset(call):
    """Acceptance: coordinator wakes up within 5 minutes after a 5-hour limit window reset without an owner."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'on_window_reset'), "Coordinator must handle window reset"
    resumed_in = rig.c.on_window_reset(window_seconds=18000)
    assert resumed_in <= 300, f"Work should resume within 300s, but took {resumed_in}s"
    rig.close()

def test_wake_does_not_poll_model(call):
    """Acceptance: the wake-up must not ask the model (0 tokens)."""
    rig = call(tempo=None)
    assert hasattr(rig.c, 'get_wake_tokens'), "Coordinator must account for tokens used during wake"
    assert rig.c.get_wake_tokens() == 0, "Wake must not poll the model (0 tokens)"
    rig.close()
