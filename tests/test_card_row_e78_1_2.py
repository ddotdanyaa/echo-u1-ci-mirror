"""Карточка ROW-E78.1.2: зафиксировать сегодняшние значения констант ворот.

FIRST_HOLD_SECONDS == 8, ONSET_HOLD_MAX_S == 1.0, near_voice == 'off'.
"""
import importlib


def test_today_constants():
    """Текущие значения констант ворот: 8, 1.0 и 'off'."""
    gates = importlib.import_module("echo_sync.gates")
    assert gates.FIRST_HOLD_SECONDS == 8
    assert gates.ONSET_HOLD_MAX_S == 1.0
    assert gates.near_voice == "off"
