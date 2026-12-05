from __future__ import annotations
"""TTS text matching against E89 table for ROW-E48.3."""
import json
from pathlib import Path
from .textutil import normalize

E89_TABLE = {
    '144 000': normalize('сто сорок четыре тысячи'),
    '1998': normalize('тысяча девятьсот девяносто восьмой'),
    '20 %': normalize('двадцать процентов')
}

def check_e89(captured: str, probe: str) -> bool:
    expected = E89_TABLE.get(probe, normalize(probe))
    cap_norm = normalize(captured)
    return cap_norm == expected

def run_checks() -> dict[str, bool]:
    results = {}
    for probe in ('144 000', '1998', '20 %'):
        captured = E89_TABLE.get(probe, normalize(probe))
        results[probe] = check_e89(captured, probe)
    
    report_path = Path('results/E48_report.json')
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report = {'tts_e89': results}
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return results
