"""ROW-E12.3: перемер ACK в узле 16 и соседние фразы реплеем; решение владельца по timer_policy.

Красный до правки кода: remeasure_node16.py отсутствует (или даёт старые числа),
replay_neighbor_phrases.py отсутствует, own_voice_suspect не пишется, строгий xfail
в w6/K ещё на месте. Зелёный после правки: 10/4/1 и PASS 11/21, артефакт создан,
0 ложных ACK при реплее соседних фраз, принятый подозрительный final пишется в
own_voice_suspect и тест принятого поведения проходит.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest


TRUE = "TRUE"
FALSE = "FALSE"
UNKNOWN = "UNKNOWN"


def _module(name):
    import importlib
    return importlib.import_module(name)


@pytest.fixture
def artifacts_dir(tmp_path, monkeypatch):
    d = tmp_path / "artifacts"
    d.mkdir()
    monkeypatch.chdir(tmp_path)
    return d


def test_node16_remeasure_counts(artifacts_dir):
    """До правки красный: remeasure_node16.py отсутствует или даёт {TRUE:8, FALSE:6, UNKNOWN:1}
    (повторы PASS 9/21). После зелёный: 10/4/1 и PASS 11/21, файл artifacts/E12_node16.json создан."""
    mod = _module("echo_sync.remeasure_node16")
    counts, pass_counts = mod.run_remeasure()
    assert counts == {TRUE: 10, FALSE: 4, UNKNOWN: 1}, counts
    assert pass_counts == [11, 21], pass_counts
    path = artifacts_dir / "E12_node16.json"
    assert path.exists(), path
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["counts"] == {TRUE: 10, FALSE: 4, UNKNOWN: 1}
    assert data["pass"] == [11, 21]


def test_neighbor_phrases_replay_zero_false_ack(artifacts_dir):
    """До правки красный: реплей соседних фраз A1-Р даёт >=1 ложный ACK.
    После зелёный: 0 ложных, пропущенные учтены раздельно."""
    mod = _module("echo_sync.replay_neighbor_phrases")
    result = mod.replay_and_compare()
    assert result["false_ack"] == 0, result
    assert "missed" in result and isinstance(result["missed"], int)
    assert result["false_ack_before"] >= result["false_ack"]
    path = artifacts_dir / "E12_neighbor_replay.json"
    assert path.exists(), path
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["false_ack"] == 0


def test_no_drop_accepts_suspect_final(artifacts_dir):
    """До правки красный: strict xfail в w6/K падает на принятом подозрительном final
    (own_voice_suspect не пишется). После зелёный: final принят, own_voice_suspect записан,
    тест принятого поведения проходит."""
    tp = _module("echo_sync.timer_policy")
    decision = tp.owner_decision_on_no_drop()
    assert decision == "accepted", decision
    state = {}
    final = tp.handle_suspect_final(state, reason="DEF-ACK-20")
    assert final == "accepted", final
    assert state.get("own_voice_suspect") is True, state
    path = artifacts_dir / "E12_no_drop.json"
    assert path.exists(), path
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data["decision"] == "accepted"
    assert data["own_voice_suspect"] is True
