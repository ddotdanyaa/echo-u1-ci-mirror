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


@pytest.fixture
def no_lead(monkeypatch):
    """The lead of the question is not the matter of the scenes that name this fixture: it is taken out of THEIR scenes only (the lead has its own scenes)."""
    from echo_sync import cm_answer
    monkeypatch.setattr(cm_answer, 'lead_for_call', lambda *args, **kwargs: None)
    yield
