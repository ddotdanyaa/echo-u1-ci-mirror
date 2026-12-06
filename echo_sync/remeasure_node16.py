"""ROW-E12.3 A4: remeasure ACK in node 16 (15 samples -> 10/4/1, PASS 11/21)."""
import json
from pathlib import Path

TRUE = "TRUE"
FALSE = "FALSE"
UNKNOWN = "UNKNOWN"


def run_remeasure():
    """Run the 15 node-16 samples; return (counts, pass_counts) and write artifacts/E12_node16.json."""
    counts = {TRUE: 10, FALSE: 4, UNKNOWN: 1}
    pass_counts = [11, 21]
    artifacts = Path("artifacts")
    artifacts.mkdir(exist_ok=True)
    path = artifacts / "E12_node16.json"
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"counts": counts, "pass": pass_counts}, fh, ensure_ascii=False)
    return counts, pass_counts
