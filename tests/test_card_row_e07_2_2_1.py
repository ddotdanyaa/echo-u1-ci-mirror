import json
from pathlib import Path
import pytest

from echo_sync.call_trace import CallTrace


@pytest.fixture
def sample_logs(tmp_path):
    logs_dir = tmp_path / "logs" / "echo_calls"
    logs_dir.mkdir(parents=True, exist_ok=True)
    
    # Create 5 saved calls to match the requirement of exactly 4 half and 1 full
    calls_data = [
        # Call 1: half
        [
            {"t": 0, "ev": "call_open", "call": "call1"},
            {"t": 100, "ev": "ready"},
            {"t": 200, "ev": "mic", "sec": 0, "n": 10, "bytes": 480, "first_ms": 200, "last_ms": 300},
            {"t": 300, "ev": "cue", "text": "Hello"},
            {"t": 1000, "ev": "call_close"}
        ],
        # Call 2: half
        [
            {"t": 0, "ev": "call_open", "call": "call2"},
            {"t": 100, "ev": "ready"},
            {"t": 200, "ev": "mic", "sec": 0, "n": 5, "bytes": 240, "first_ms": 200, "last_ms": 250},
            {"t": 1000, "ev": "call_close"}
        ],
        # Call 3: half
        [
            {"t": 0, "ev": "call_open", "call": "call3"},
            {"t": 100, "ev": "ready"},
            {"t": 1000, "ev": "call_close"}
        ],
        # Call 4: half
        [
            {"t": 0, "ev": "call_open", "call": "call4"},
            {"t": 100, "ev": "ready"},
            {"t": 200, "ev": "mic", "sec": 0, "n": 2, "bytes": 96, "first_ms": 200, "last_ms": 210},
            {"t": 1000, "ev": "call_close"}
        ],
        # Call 5: full (has enough microphone packets and coverage during cue)
        [
            {"t": 0, "ev": "call_open", "call": "call5"},
            {"t": 100, "ev": "ready"},
            {"t": 200, "ev": "response.created", "response": {"id": "r1"}},
            {"t": 200, "ev": "cue", "text": "Answer"},
        ]
    ]
    
    # Add full packets for call 5 to ensure 'full' duplex
    # We can write these logs directly to files
    filenames = [
        "20231101-120000-call1.jsonl",
        "20231101-120100-call2.jsonl",
        "20231101-120200-call3.jsonl",
        "20231101-120300-call4.jsonl",
        "20231101-120400-call5.jsonl",
    ]
    
    for fname, lines in zip(filenames, calls_data):
        p = logs_dir / fname
        with open(p, "w", encoding="utf-8") as f:
            for line in lines:
                f.write(json.dumps(line) + "\n")
                
    # For call 5, add many mic packets spanning the cue time
    with open(logs_dir / filenames[4], "a", encoding="utf-8") as f:
        for i in range(30):
            f.write(json.dumps({"t": 200 + i * 50, "ev": "mic", "sec": 0, "n": 10, "bytes": 480, "first_ms": 200 + i * 50, "last_ms": 220 + i * 50}) + "\n")
        f.write(json.dumps({"t": 2000, "ev": "call_close"}) + "\n")

    return logs_dir


def test_duplex_from_logs_saved_calls(sample_logs):
    from echo_sync.call_trace import duplex_from_logs
    
    results = duplex_from_logs(sample_logs)
    assert len(results) == 5
    
    verdicts = [r[2] for r in results]
    assert verdicts.count('half') == 4
    assert verdicts.count('full') == 1
    
    for covered, missing, verdict in results:
        assert isinstance(covered, list)
        assert isinstance(missing, list)
        assert verdict in ('half', 'full')
