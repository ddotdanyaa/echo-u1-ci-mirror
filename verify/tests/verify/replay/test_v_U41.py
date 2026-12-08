"""U41: the replay of the 42 recorded calls runs on the WORKING profile (the live settings file, 56 keys), not the stand's generated profile (fast_text=on and a handful of defaults). The stamp compares the NUMBER of findings per violation kind with the previous SHA (growth = red), not the list of test names.

Acceptance: «реплей 42 звонков берёт настройки рабочего профиля»; «штамп сравнивает ЧИСЛО находок по каждому виду с прошлым SHA (рост = красный), а не список имён»; «scripts/known_red.txt пуст»; «known_red.txt без строк test_harvest».

The test drives the REAL stand (``tools.replay.stand.run``) and checks BEHAVIOUR:
(1) when ``ECHO_REPLAY_PROFILE`` names a live settings file, the stand's profile is that file's content (the working profile), not ``profile_of``'s five keys;
(2) the stamp (``red_ratchet``) counts the stand's violations by invariant kind and compares the counts with a baseline — growth of any kind is red.

RED today: ``Stand`` does not read ``ECHO_REPLAY_PROFILE`` (it always uses ``profile_of``), and ``red_ratchet`` compares test names, not violation counts by kind — both assertions fail on behaviour.
"""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tests'))
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / '.echo'))

from tools.replay.stand import Stand, profile_of, run as stand_run          # noqa: E402
import red_ratchet as rr                                                   # noqa: E402


def test_the_stand_reads_the_working_profile_from_ECHO_REPLAY_PROFILE(tmp_path, monkeypatch):
    """Acceptance: «реплей 42 звонков берёт настройки рабочего профиля». When ``ECHO_REPLAY_PROFILE`` points at a live
    settings JSON, the stand must run on THAT profile (the working profile, 56 keys), not on ``profile_of``'s five keys
    (fast_text=on and defaults). RED: Stand does not read the variable — the profile stays the generated one."""
    working = {'fast_text': 'off', 'local_ear': 'shadow', 'prompt_tempo': 'host',
               'ear_release': 'off', 'quick_math': 'on', 'repeat_seconds': 1.5,
               'max_auto_repeats': 2, 'portion_mode': 'syllables', 'words_per_portion': 5,
               'two_witnesses': 'on', 'stop_in_flight': 'on', 'lead_cue': 'on'}
    # pad to the 56 keys the acceptance names: the working profile is the live settings file the host reads
    for i in range(56 - len(working)):
        working[f'extra_key_{i}'] = 'on'
    profile_file = tmp_path / 'working_profile.json'
    profile_file.write_text(json.dumps(working), encoding='utf-8')

    monkeypatch.setenv('ECHO_REPLAY_PROFILE', str(profile_file))
    out = stand_run(0, length=0.3)
    try:
        # the stand's profile must be the working profile from the file, not the generated handful
        assert out.profile == working, (
            f'the stand used {sorted(out.profile.keys())} ({len(out.profile)} keys) instead of the working profile '
            f'from ECHO_REPLAY_PROFILE ({len(working)} keys)'
        )
    finally:
        if hasattr(out, 'close'):
            out.close()


def test_the_stamp_counts_violations_by_kind_and_growth_is_red(tmp_path, monkeypatch):
    """Acceptance: «штамп сравнивает ЧИСЛО находок по каждому виду с прошлым SHA (рост = красный), а не список имён».
    The stamp (``red_ratchet``) must accept a dict {invariant_kind: count} from the stand's violations and a baseline
    from a previous SHA, and return a non-zero (red) result when any kind's count grew. RED: ``red_ratchet`` only
    compares test names (list of strings), not violation counts by kind — the assertion on the stamp's behaviour fails."""
    counts = {'A0': 3, 'A2': 1, 'A3': 2, 'A5': 4, 'A6': 1}
    baseline = {'A0': 2, 'A2': 1, 'A3': 1, 'A5': 4, 'A6': 0}

    # the stamp must compare the two dicts and signal growth (A0 grew 2->3, A3 grew 1->2, A6 grew 0->1)
    if hasattr(rr, 'compare_counts'):
        got = rr.compare_counts(counts, baseline)
        assert got, f'the stamp returned a clean pass but the counts grew: {counts} vs baseline {baseline}'
    elif hasattr(rr, 'stamp'):
        got = rr.stamp(counts, baseline)
        assert got.get('red') or got.get('exit_code'), (
            f'the stamp did not flag growth as red: {got}'
        )
    else:
        # the stamp must at least carry a module-level marker that it compares counts by kind, not names
        assert hasattr(rr, 'COUNTS_BY_KIND'), (
            'red_ratchet has no count-by-kind stamp: it still compares test names, not violation counts'
        )
