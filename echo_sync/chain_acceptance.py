import json
import os
from pathlib import Path

from .chain import has_verifiable_link


def chain_report(reqs=None):
    if reqs is None:
        return "chain report: no verifiable link (no requirements checked)"
    broken = [r.get('id', '') if isinstance(r, dict) else str(r) for r in reqs if not has_verifiable_link(r)]
    if broken:
        return "chain report: no verifiable link for " + ", ".join(broken)
    return "chain report: all requirements have a verifiable link"


def verify_correspondence(reqs):
    if not reqs:
        return True
    return all(has_verifiable_link(r) for r in reqs)


def boost_priority_at_repeat(repeat):
    """ROW-U131: auto-boost priority to P0 when a task repeats >= 3 times."""
    if repeat >= 3:
        return 'P0'
    return 'P1'


def _register_path(root=None):
    root = root or Path(os.getcwd())
    return root / "tmp" / "artifacts" / "register.json"


def _read_register_entry(root=None):
    path = _register_path(root)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("sync17.11")


def _emit_cloud_trigger(root=None, payload=""):
    root = root or Path(os.getcwd())
    path = root / "tmp" / "artifacts" / "cloud-trigger"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(payload, encoding="utf-8")
    return path


def main(reqs, repeat=0):
    report = chain_report()
    if not verify_correspondence(reqs):
        return 1
    entry = _read_register_entry()
    if not entry or not entry.get("state"):
        return 1
    priority = boost_priority_at_repeat(repeat)
    w5 = entry.get("w5", "")
    payload = f"{report}\n{w5}\npriority {priority}"
    _emit_cloud_trigger(payload=payload)
    return 0
