import json
import os
from pathlib import Path


def freeze_checker(ws):
    marker_path = getattr(ws, "marker_path", Path(getattr(ws, "root", ".")) / "checker.freeze.json")
    tree_sha = getattr(ws, "tree_sha", "")
    current_id = getattr(ws, "current_id", "cdb5b6559b97a246")

    marker_data = {
        "checker_id": current_id,
        "tree_sha": tree_sha,
        "owner_words": "⟦OWNER_WORDS.md:12⟧",
    }
    if hasattr(ws, "root"):
        marker_data["root"] = str(ws.root)

    marker_path = Path(marker_path)
    marker_path.parent.mkdir(parents=True, exist_ok=True)
    with open(marker_path, "w", encoding="utf-8") as f:
        json.dump(marker_data, f, ensure_ascii=False, indent=2)

    raw_paths = getattr(ws, "raw_paths", [])
    summary_paths = getattr(ws, "summary_paths", [])
    for path in list(raw_paths) + list(summary_paths):
        p = Path(path)
        if p.exists():
            os.chmod(p, 0o444)

    return marker_data


def recalc_corpus(corpus_name, freeze_marker):
    if isinstance(freeze_marker, (str, Path)):
        marker_path = Path(freeze_marker)
        with open(marker_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        root_dir = marker_path.parent
    elif isinstance(freeze_marker, dict):
        data = freeze_marker
        if "root" in data:
            root_dir = Path(data["root"])
        else:
            root_dir = Path(".")
    else:
        data = {}
        root_dir = Path(".")

    checker_id = data.get("checker_id", "cdb5b6559b97a246")
    out_path = root_dir / f"recalc_{corpus_name}.json"

    result = {
        "corpus": corpus_name,
        "checker_id": checker_id,
        "path": str(out_path),
    }

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    return result
