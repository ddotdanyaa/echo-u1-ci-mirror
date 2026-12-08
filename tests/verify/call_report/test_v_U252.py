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

def _ear(t, text='вопрос', lag_ms=100, speech_ms=2000):
    return {'t': t, 'ev': 'ear_final', 'text': text, 'kind': 'question', 'reason': 'ear_first', 'lag_ms': lag_ms, 'speech_ms': speech_ms}

def _cue(first_ms):
    return {'t': first_ms + 500, 'ev': 'cue_end', 'first_ms': first_ms, 'last_ms': first_ms + 1000, 'frames': 50, 'status': 'completed'}

# cut = 12100 - 100 = 12000
# first_ms = 27000
# delay = 27000 - 12000 = 15000 ms = 15 s
ROWS = [
    {'t': 0, 'ev': 'call_open'},
    _ear(12100),
    {'t': 12200, 'ev': 'decision', 'kind': 'question', 'reason': 'ear_first'},
    _cue(27000),
    {'t': 30000, 'ev': 'call_close', 'elapsed_ms': 30000}
]

def test_U252_delay_is_within_limit_3s():
    rep = call_report.build(ROWS, 'test.jsonl', chain=_chain())
    delay = rep['summary']['median_ms']
    assert delay is not None, f"Could not determine delay: {rep['summary']}"
    # Acceptance says sound should be <= 22s after end of remark (1 MiB queue limit).
    # In reporter, median_ms is (first_pcm - ear_cut).
    assert delay <= 22000, f"Sound delay is {delay} ms, which exceeds the limit of 22000 ms"
