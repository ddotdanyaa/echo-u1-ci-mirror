import json
from pathlib import Path

REGISTER_PATH = Path("register") / "sync17.11.json"


def record(state, commit, ref, link):
    """Persist the [sync17.11] register entry for the cloud-run gate."""
    path = Path(REGISTER_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "state": state,
        "commit": commit,
        "ref": ref,
        "link": link,
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(entry, fh, ensure_ascii=False)
