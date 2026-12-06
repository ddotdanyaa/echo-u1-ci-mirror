"""U167: the after-call report divides the answers of a call into four groups and takes its median from the right one only: valid (the first sound after the end of the listener's speech), premature (the first sound BEFORE the end of
the speech: a negative delay), stale (a sound that no end of speech of this call stands behind) and unanswered (speech with a text that no sound followed).

``tools/call_report.build(rows, name, chain)`` gets ``summary['groups']`` = {valid, premature, stale, unanswered} and ``summary['median_ms']`` over the valid ones only; a negative delay is evidence of an early sound, never a speed-up.
The journal rows have the shape ``tests/test_w9_call_report.py`` uses; the chain is the one of cloud_context/scripts/latency_chain.py, carried here as ``latency_chain_kit.py`` (the file is not in claude/one). Not run on the laptop."""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'tools'))
import call_report  # noqa: E402


def _chain():
    spec = importlib.util.spec_from_file_location('latency_chain_kit', Path(__file__).with_name('latency_chain_kit.py'))
    module = importlib.util.module_from_spec(spec)
    sys.modules['latency_chain_kit'] = module
    spec.loader.exec_module(module)
    return module


def _ear(t, text='слова'):
    return {'t': t, 'ev': 'ear_final', 'text': text, 'kind': 'question', 'reason': 'question_word', 'lag_ms': 120, 'decode_ms': 50, 'speech_ms': 2000}


def _cue(first):
    return {'t': first + 3000, 'ev': 'cue_end', 'status': 'completed', 'first_ms': first, 'last_ms': first + 3000, 'frames': 150, 'text': 'x'}


ROWS = [
    {'t': 0, 'ev': 'call_open', 'wall': 'x', 'source': 'phone'}, {'t': 3000, 'ev': 'ready'},
    _ear(12100), {'t': 12500, 'ev': 'decision', 'kind': 'question', 'reason': 'ear_first'}, _cue(14000),      # valid: 2020 ms after the end of speech
    _ear(30100), {'t': 30200, 'ev': 'decision', 'kind': 'question', 'reason': 'ear_first'}, _cue(29500),      # premature: the sound began 480 ms before the speech was over
    _cue(45000),                                                                                           # stale: no speech of this call stands behind it
    _ear(60100),                                                                                           # unanswered: a text, no sound after it
    {'t': 70000, 'ev': 'call_close', 'elapsed_ms': 70000},
]


def test_the_four_groups_are_counted_and_the_median_is_of_the_valid_ones_only():
    rep = call_report.build(ROWS, 'x.jsonl', chain=_chain())
    groups = rep['summary'].get('groups')
    assert groups == {'valid': 1, 'premature': 1, 'stale': 1, 'unanswered': 1}, (groups, rep['summary'])
    assert rep['summary']['median_ms'] == 2020, rep['summary']


def test_a_negative_delay_is_never_in_the_median():
    rep = call_report.build(ROWS, 'x.jsonl', chain=_chain())
    assert rep['summary'].get('groups') is not None and rep['summary']['median_ms'] >= 0, rep['summary']
