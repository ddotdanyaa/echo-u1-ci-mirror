"""ROW-E48.3: the TTS-bound text for '144 000', '1998', '20 %' must equal the E89 table forms.

The test drives the real probe-building path (tools/brain_eval.py) and the real
``echo_sync.tts_text_check.check_e89`` checker the card names. Before the code edit
the captured text for at least one probe does not match E89, so the test is red;
after the text-normalisation edit it is green.
"""
import json
from pathlib import Path

import pytest


PROBES = ('144 000', '1998', '20 %')


def _build_probe_text(probe):
    """Build the TTS-bound string for a probe the same way the release harness does."""
    from tools.brain_eval import build_probe_text
    return build_probe_text(probe)


def _check_e89(captured, probe):
    from echo_sync.tts_text_check import check_e89
    return check_e89(captured, probe)


def test_tts_text_matches_e89_table(tmp_path, monkeypatch):
    report_path = tmp_path / "E48_report.json"
    monkeypatch.setattr("echo_sync.tts_text_check.E48_REPORT_PATH", str(report_path))

    verdicts = {}
    for probe in PROBES:
        captured = _build_probe_text(probe)
        verdicts[probe] = bool(_check_e89(captured, probe))

    report = {"tts_e89": verdicts}
    report_path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")

    loaded = json.loads(report_path.read_text(encoding="utf-8"))
    assert loaded.get("tts_e89") == {p: True for p in PROBES}, loaded.get("tts_e89")


def test_e89_checker_is_deterministic(tmp_path, monkeypatch):
    from echo_sync.tts_text_check import check_e89

    first = {}
    second = {}
    for probe in PROBES:
        captured = _build_probe_text(probe)
        first[probe] = bool(check_e89(captured, probe))
        second[probe] = bool(check_e89(captured, probe))

    assert first == second
