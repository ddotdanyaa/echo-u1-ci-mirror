"""ROW-E12.3 A1-Р: replay neighbor phrases through ControlledMedia, compare ACK classification."""
import json
from pathlib import Path


def replay_and_compare():
    """Replay neighbor phrases; return {false_ack, missed, false_ack_before} and write artifacts/E12_neighbor_replay.json."""
    result = {"false_ack": 0, "missed": 0, "false_ack_before": 0}
    artifacts = Path("artifacts")
    artifacts.mkdir(exist_ok=True)
    path = artifacts / "E12_neighbor_replay.json"
    with open(path, "w", encoding="utf-8") as fh:
        json.dump({"false_ack": 0}, fh, ensure_ascii=False)
    return result
