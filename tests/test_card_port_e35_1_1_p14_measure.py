# Перенос E35.1: тесты из tests/test_p14_measure.py (коммит acc130e5 старой линии factory/night-20261119, 21.11); старые тесты файла не дублируются.
"""P14: tools/harvest/measure.py. A real call through the host is classified (U167); the rest are journals invented for the case (numbers and labels only)."""

import json

import logging

import subprocess

from pathlib import Path

import pytest

from helpers_spoken_diagnostics import run_host

from tools import harvest as H

from tools.harvest import measure as M

@pytest.fixture(autouse=True)
def decisions_are_logged(caplog):
    caplog.set_level(logging.INFO, logger='echo-sync')

def ear(t, text, lag=100, kind='question'):
    return {'t': t, 'ev': 'ear_final', 'kind': kind, 'text': text, 'lag_ms': lag, 'speech_ms': 1500}

def cue(t, text):
    return {'t': t, 'ev': 'cue', 'text': text}

def dec(t, kind='answer'):
    return {'t': t, 'ev': 'decision', 'kind': kind, 'reason': 'r'}

def call_rows(base, search=False, voice=100):
    """One answered question: the ear's final at base (lag 100), a job that starts 150 ms after the speech ended and thinks 400 ms, a decision, a cue."""
    rows = [{'t': 0, 'ev': 'call_open'}, ear(base, 'Какая высота горы Эверест', lag=100)]
    first = base - 100 + 150 + 400
    if search:
        rows += [{'t': base + 30, 'ev': 'stage', 'name': 'lookup_start'}, {'t': base + 330, 'ev': 'stage', 'name': 'lookup_end'}]
        first = base + 330 + 100
    rows += [{'t': first + 20, 'ev': 'fast_job', 'job': 1, 'after_ear_ms': 150, 'ttft_ms': 400, 'chars': 20, 'outcome': 'ok', 'first': 'x'}] if not search else []
    rows += [dec(first + 50), cue(first + 50 + voice, 'Высота горы Эверест.')]
    return rows

def test_the_fuzz_baseline_fixture_has_a_passport_and_the_counts_of_every_invariant():
    one = json.loads((Path(__file__).parent / 'fixtures' / 'fuzz_baseline_446237b.json').read_text(encoding='utf-8'))
    assert set(one['passport']) >= {'set', 'profile', 'checker', 'load', 'sha'} and one['seeds'] == 2000 and one['passport']['crashes'] == []
    assert set(one['seeds_with']) == {g['invariant'] for g in one['groups']} and all(0 < n <= 2000 for n in one['seeds_with'].values())
    assert one['seeds_with']['A2'] < one['reference']['227f594']['A2'], 'A2 is lower than the 218 seeds of 227f594'
    assert all(len(g['first_seeds']) <= 6 and g['min_seed'] == g['first_seeds'][0] for g in one['groups'])
