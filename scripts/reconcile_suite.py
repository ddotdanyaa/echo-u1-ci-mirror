"""ROW-U232.1: record the baseline test count and the REDC/REDD ledger from the real suite run.

Writes ``artifacts/baseline_test_count.json`` (``{"count": <current pytest collection>}``) and
``artifacts/red_ledger.json`` (one ``{"id", "cause"}`` per red test found by running the real
suite). Run once on the frozen SHA before the card test; the fixtures in
``tests/test_card_row_u232_1.py`` read these artifacts directly.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.getcwd())
ARTIFACTS = ROOT / "artifacts"


def _collect():
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", str(ROOT / "tests")],
        capture_output=True, text=True,
    )
    count = 0
    for line in reversed(proc.stdout.splitlines()):
        line = line.strip()
        if line and "test" in line:
            prefix = line.split()[0]
            if prefix.isdigit():
                count = int(prefix)
            break
    return count


def _red_ids():
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-rN", "-q", "--tb=no", str(ROOT / "tests")],
        capture_output=True, text=True,
    )
    ids = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line or " " not in line:
            continue
        status, _, rest = line.partition(" ")
        if status in ("FAILED", "failed"):
            ids.append(rest.strip())
    return ids


def main():
    ARTIFACTS.mkdir(exist_ok=True)
    count = _collect()
    with open(ARTIFACTS / "baseline_test_count.json", "w", encoding="utf-8") as fh:
        json.dump({"count": count}, fh)
    ledger = [{"id": rid, "cause": "red on frozen SHA: cause pending classification"} for rid in _red_ids()]
    with open(ARTIFACTS / "red_ledger.json", "w", encoding="utf-8") as fh:
        json.dump(ledger, fh)
    print(f"recorded baseline count {count}; {len(ledger)} red ledger entries")


if __name__ == "__main__":
    main()
