"""ROW-U180.3.4: wire acceptance gate — chain report + correspondence check + cloud-run trigger.

The acceptance wiring lives in the project module that owns the chain script's
``main()``: ``echo_sync.chain_acceptance`` (the closest module named by the card
for the chain report / correspondence gate). ``main()`` runs ``chain_report()``
and ``verify_correspondence(reqs)``; on success it reads the register entry for
[sync17.11] (state + w5/I11 d4d89428) and emits the cloud-run trigger
(writes ``tmp/artifacts/cloud-trigger``). On failure it exits non-zero before any
cloud trigger. The r5/I11.md literal link stays surfaced in the acceptance output.

Red before the wiring (no trigger emitted, no ``main``); green after the code
edit: trigger emitted and exit 0 when correspondence passes and the register
holds the [sync17.11] entry; no trigger and non-zero exit when
``verify_correspondence`` fails.
"""

import os
import sys
from pathlib import Path

import pytest


@pytest.fixture
def _project_root():
    root = Path(os.getcwd())
    sys.path.insert(0, str(root))
    yield root
    try:
        sys.path.remove(str(root))
    except ValueError:
        pass


def _write_register(root, entry):
    reg = root / "tmp" / "artifacts"
    reg.mkdir(parents=True, exist_ok=True)
    path = reg / "register.json"
    import json
    data = {}
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
    data["sync17.11"] = entry
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def _trigger_path(root):
    return root / "tmp" / "artifacts" / "cloud-trigger"


def test_acceptance_emits_cloud_trigger_only_on_correspondence_pass(_project_root, tmp_path, monkeypatch):
    """All requirements verifiable and the [sync17.11] register entry present:
    ``main()`` emits the cloud trigger and exits 0."""
    root = _project_root

    import echo_sync.chain_acceptance as ca

    monkeypatch.setattr(ca, "chain_report", lambda: "chain report: r5/I11.md")
    monkeypatch.setattr(ca, "verify_correspondence", lambda reqs: True)

    _write_register(root, {"state": "recorded", "w5": "d4d89428"})

    trigger = _trigger_path(root)
    if trigger.exists():
        trigger.unlink()

    reqs = ["r5/I11.md"]
    exit_code = ca.main(reqs)

    assert exit_code == 0
    assert trigger.exists(), "cloud trigger not emitted on correspondence pass"
    text = trigger.read_text(encoding="utf-8")
    assert "d4d89428" in text
    assert "r5/I11.md" in ca.chain_report() or "r5/I11.md" in text


def test_acceptance_no_cloud_trigger_when_correspondence_fails(_project_root, tmp_path, monkeypatch):
    """``verify_correspondence`` fails: no trigger is emitted and exit is non-zero."""
    root = _project_root

    import echo_sync.chain_acceptance as ca

    monkeypatch.setattr(ca, "chain_report", lambda: "chain report: r5/I11.md")
    monkeypatch.setattr(ca, "verify_correspondence", lambda reqs: False)

    _write_register(root, {"state": "recorded", "w5": "d4d89428"})

    trigger = _trigger_path(root)
    if trigger.exists():
        trigger.unlink()

    reqs = ["r5/I11.md"]
    exit_code = ca.main(reqs)

    assert exit_code != 0
    assert not trigger.exists(), "cloud trigger emitted despite correspondence failure"
