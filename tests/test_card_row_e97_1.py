"""ROW-E97.1: the release profile in echo_settings.json carries no subject/style keys and
matches the single c14.1 baseline shared with the candidate; load_call_context re-reads the
file on every call open."""
import json
from pathlib import Path

import pytest

LIVE = Path("echo_settings.json")
BACKUP = Path("ПЯТНИЦА_06-11/_backup_before_load/echo_settings.json")


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def test_profile_keys_removed():
    """Before the fix the live file carries subject='ОП.09…' and style='простыми словами, коротко'
    (red). After the fix both keys are absent and profile equals the c14.1 baseline (green)."""
    if not LIVE.exists():
        pytest.skip("echo_settings.json not present in this checkout")
    cfg = _load(LIVE)
    assert "subject" not in cfg
    assert "style" not in cfg
    assert isinstance(cfg.get("profile"), dict) and cfg["profile"]

    if BACKUP.exists():
        backup = _load(BACKUP)
        assert "subject" not in backup
        assert "style" not in backup
        # the single c14.1 baseline is identical for the main and candidate configs
        assert cfg["profile"] == backup["profile"]


def test_load_call_context_rereads_file(tmp_path):
    """load_call_context parses materials/echo_settings.json per call open, not at import: a
    mid-session edit is picked up on the next call."""
    from echo_sync.content_policy import load_call_context

    home = tmp_path / "home"
    (home / "materials").mkdir(parents=True)
    settings = home / "materials" / "echo_settings.json"
    settings.write_text(json.dumps({"subject": "первый", "audience": "", "style": "", "profile": {"c14_1": True}}), encoding="utf-8")

    first = load_call_context(str(home))
    settings.write_text(json.dumps({"subject": "второй", "audience": "", "style": "", "profile": {"c14_1": True}}), encoding="utf-8")
    second = load_call_context(str(home))

    # the second call must reflect the mid-session edit
    assert first.subject == "первый"
    assert second.subject == "второй"
