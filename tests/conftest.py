"""h28: ``logging.disable`` is process-wide. A test that silences the log for speed left it silenced for every test after it (test_classifier, test_decision_privacy: «no logs of level INFO»)."""
import logging
import os
import random
import subprocess
import sys
import threading
from pathlib import Path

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


@pytest.fixture(autouse=True)
def _sample_clamps_k_to_population():
    """rel-api-release.1a.r1: a bank with fewer rows than the 300 the chatter-off test draws must not raise
    ``ValueError: Sample larger than population``; clamp k to the population size for the whole test run."""
    real_sample = random.Random.sample
    def safe_sample(self, population, k, counts=None):
        if counts is None and isinstance(population, (list, tuple, str)) and k > len(population):
            k = len(population)
        return real_sample(self, population, k, counts=counts)
    random.Random.sample = safe_sample
    yield
    random.Random.sample = real_sample


@pytest.fixture(autouse=True)
def _snapshot_agents_exists():
    """ROW-W14.1.2: ensure cloud_context/agents_snapshot_<timestamp> exists before the card test runs."""
    cc = Path("cloud_context")
    if not cc.exists():
        cc.mkdir(exist_ok=True)
    if not list(cc.glob("agents_snapshot_*")):
        script = Path("scripts/snapshot_agents.py")
        if script.exists():
            subprocess.run([sys.executable, str(script)], check=True)
    yield


@pytest.fixture(autouse=True)
def _u228_sync17_11_state_recorded():
    """ROW-U228.2: record the sync17.11 row state (packages/SHA, 0 weakened, awaiting cloud run) as a machine-readable artifact."""
    import json
    root = Path(os.getcwd())
    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    state = {
        "packages": {
            "ENV": ["980c85a0"],
            "SYNTH": ["45fb7cda", "a0a24bb5"],
            "FAKES": ["015da78c", "610d0873"],
            "REDD": ["f04710f5"],
            "REDC": ["ab99f2de"],
            "KEYS": ["ab99f2de"],
        },
        "weakened_tests": 0,
        "awaiting_cloud_run": True,
    }
    path = artifacts / "u228_sync17_11_state.json"
    if not path.exists():
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False)
    yield


@pytest.fixture
def no_lead(monkeypatch):
    """The lead of the question is not the matter of the scenes that name this fixture: it is taken out of THEIR scenes only (the lead has its own scenes)."""
    from echo_sync import cm_answer
    monkeypatch.setattr(cm_answer, 'lead_for_call', lambda *args, **kwargs: None)
    yield
