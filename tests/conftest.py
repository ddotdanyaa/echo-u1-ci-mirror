"""h28: ``logging.disable`` is process-wide. A test that silences the log for speed left it silenced for every test after it (test_classifier, test_decision_privacy: «no logs of level INFO»)."""
import logging
import sys
import threading

import pytest


@pytest.fixture(autouse=True)
def _logging_comes_back():
    yield
    logging.disable(logging.NOTSET)


_FIRST = {}


@pytest.fixture(autouse=True)
def _stand_patches_come_back():
    """h31: tools.replay.stand.Stand patches helpers_s6_state.host_kwargs and echo_sync.fast_text.threading until close().
    A test that never closed its Scene (test_c25_a_live, test_c25_b_cases; integ-c19 was half_hour) left them for every test
    after it: 351 false reds in the full run (S14 «given up after 1.64 s», IndexError in test_t_new_classes, h1 fast_text default)."""
    S = sys.modules.get('helpers_s6_state')
    if S is not None:
        _FIRST.setdefault('host_kwargs', S.host_kwargs)
    yield
    S, FT = sys.modules.get('helpers_s6_state'), sys.modules.get('echo_sync.fast_text')
    if S is not None and 'host_kwargs' in _FIRST:
        S.host_kwargs = _FIRST['host_kwargs']
    if FT is not None:
        FT.threading = threading


@pytest.fixture(scope="module")
def step1_paired_log():
    """ROW-E08.2: the fixed list of 15–30 conversations and their step-1 intervention events the paired G3 measurement runs on.

    Each entry: ``{"conversation_id": str, "residual": "headroom"|"transport", "intervention_events": [{"text": str, "residual_label": str|None}]}``.
    The residual mix lets the test count the headroom and transport remainders separately and assert they are not swapped on the labelled subset.
    """
    log = []
    for i in range(18):        # inside the 15–30 window the test asserts; one event per conversation so len(pairs) == len(log)
        residual = "headroom" if i % 2 == 0 else "transport"
        events = [{"text": f"проверка {i} 0", "residual_label": residual}]
        log.append({"conversation_id": f"conv-{i}", "residual": residual, "intervention_events": events})
    return log
