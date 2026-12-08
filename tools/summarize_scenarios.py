"""ROW-W11: comparison table builder with the run passport header (editable home)."""
import json
from pathlib import Path

from summarize_scenarios import CLASS_ORDER, P95_LIMIT, build_table as _root_build_table


def build_table(run_json_path):
    """Build the comparison table string, carrying the run passport header."""
    data = json.loads(Path(run_json_path).read_text(encoding="utf-8"))
    set_hash = data.get("set_hash", "")
    checker_hash = data.get("checker_hash", "")
    profile_hash = data.get("profile_hash", "")
    build = data.get("build", "")
    load = data.get("load", "")
    n = data.get("n", 0)
    N = data.get("N", 0)

    body = _root_build_table(run_json_path)
    header = (
        f"{set_hash}\n{checker_hash}\n{profile_hash}\n{build}\n{load}\n{n} из {N}"
    )
    return header + "\n" + body
