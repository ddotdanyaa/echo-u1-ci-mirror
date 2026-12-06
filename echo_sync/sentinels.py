import json


EVIDENCE_STORE = "sentinels.json"


def load_sentinel(sentinel_id):
    """Load a sentinel record from the evidence store."""
    try:
        with open(EVIDENCE_STORE, encoding="utf-8") as fh:
            data = json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"id": sentinel_id, "status": "open"}
    if isinstance(data, dict):
        return data
    return {"id": sentinel_id, "status": "open"}


def close_sentinel(sentinel_id, *, status, cloud_run_link, evidence_ref):
    """Close a sentinel record with green cloud run evidence."""
    record = load_sentinel(sentinel_id)
    record["status"] = status
    record["cloud_run_link"] = cloud_run_link
    record["evidence_ref"] = evidence_ref
    with open(EVIDENCE_STORE, "w", encoding="utf-8") as fh:
        json.dump(record, fh, ensure_ascii=False)
    return record
