"""ROW-E55.1.1.4: journal counters for cancel-with-new-job and cold-TLS connections."""
import json
from pathlib import Path


def read_counters(directory, line_id=None):
    """Read the counter records written for ``line_id`` (all lines when None) from the journal in ``directory``."""
    path = Path(directory) / "journal.jsonl" if directory else None
    records = []
    if path and path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except Exception:
                continue
            if line_id is None or record.get("line_id") == line_id:
                records.append(record)
    return records
