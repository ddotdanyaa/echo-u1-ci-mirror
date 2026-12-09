"""ROW-W11: comparison table builder with the run passport header (editable home)."""
import json
from pathlib import Path

from summarize_scenarios import CLASS_ORDER, P95_LIMIT, build_table as _root_build_table


def build_table(run_json_path):
    """Build the comparison table string, carrying the run passport header.

    Every class row also carries the contract column «пригодно X из N»
    (suitable answers out of the total questions in the denominator),
    echoing the counts the run recorded.
    """
    data = json.loads(Path(run_json_path).read_text(encoding="utf-8"))
    set_hash = data.get("set_hash", "")
    checker_hash = data.get("checker_hash", "")
    profile_hash = data.get("profile_hash", "")
    build = data.get("build", "")
    load = data.get("load", "")
    n = data.get("n", 0)
    N = data.get("N", 0)
    classes = data.get("classes", {})

    body = _root_build_table(run_json_path)
    lines = body.splitlines()
    out = []
    for line in lines:
        if line.split("\t")[0] in CLASS_ORDER:
            row = classes.get(line.split("\t")[0], {})
            suitable = row.get("suitable", 0)
            total = row.get("total", 0)
            line = line + f"\tпригодно {suitable} из {total}"
        out.append(line)
    body = "\n".join(out)

    header = (
        f"{set_hash}\n{checker_hash}\n{profile_hash}\n{build}\n{load}\n{n} из {N}"
    )
    return header + "\n" + body
