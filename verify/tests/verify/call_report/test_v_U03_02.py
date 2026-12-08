"""U03-02: the after-call report carries the same scale the owner sees on screen - seconds, not only milliseconds.

``tools/call_report.build(rows, name, chain)`` returns ``summary`` with ``median_ms`` / ``p90_ms`` / ``max_ms`` and
``step_totals_ms`` (milliseconds only, no seconds field). The owner reads seconds on the screen; the call report must
offer the same scale: ``median_s`` / ``p90_s`` / ``max_s`` (a string like '1.40', '—' when there is no value) and
``step_totals_s`` (the same step keys, seconds strings). The chain kit already owns the ``sec`` helper that formats
ms -> seconds with two digits; the report must use it (or an equivalent), not a new formatting of its own.
The journal rows have the shape ``tests/test_w9_call_report.py`` uses; the chain is ``latency_chain_kit.py``
(the file is not in claude/one). Not run on the laptop."""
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
    _ear(12100), {'t': 12500, 'ev': 'decision', 'kind': 'question', 'reason': 'ear_first'}, _cue(14000),
    {'t': 70000, 'ev': 'call_close', 'elapsed_ms': 70000},
]


def test_the_summary_has_seconds_fields_alongside_the_millisecond_ones():
    rep = call_report.build(ROWS, 'x.jsonl', chain=_chain())
    summary = rep['summary']
    assert summary.get('median_s') is not None, summary
    assert summary.get('p90_s') is not None, summary
    assert summary.get('max_s') is not None, summary
    assert summary.get('step_totals_s') is not None, summary


def test_seconds_values_match_the_millisecond_scale_of_the_same_name():
    rep = call_report.build(ROWS, 'x.jsonl', chain=_chain())
    summary = rep['summary']
    chain = _chain()
    median_ms = summary.get('median_ms')
    assert summary.get('median_s') == chain.sec(median_ms), (summary.get('median_s'), median_ms)
    assert summary.get('max_s') == chain.sec(summary.get('max_ms')), (summary.get('max_s'), summary.get('max_ms'))
    totals_ms = summary.get('step_totals_ms', {})
    totals_s = summary.get('step_totals_s', {})
    assert set(totals_s) == set(totals_ms), (totals_s, totals_ms)
    for key, ms in totals_ms.items():
        assert totals_s[key] == chain.sec(ms), (key, totals_s[key], ms)
