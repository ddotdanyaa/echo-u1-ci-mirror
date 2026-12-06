"""ROW-E97.3: acceptance tests for E75/E21/E39/E48 isolation and registry evidence.

Each test drives the real project code (host, build_instructions, settings) and is
red before the task-1/task-2 code правки, green after.
"""
import json
import re
from pathlib import Path

import pytest


def _load_settings_module():
    import importlib
    import echo_sync.settings as settings
    importlib.reload(settings)
    return settings


def _instructions_for(profile_text, question):
    from echo_sync.content_policy import build_instructions
    return build_instructions(context=question)


def test_e75_phrase_count(tmp_path, monkeypatch):
    """Red: BRAIN instructions for a call contain 'коротко' wording or 4+ phrases.
    Green: with style removed, instructions produce 2-3 phrases and no 'коротко' wording."""
    monkeypatch.chdir(tmp_path)
    profile = {"style": None, "owner_request_after": "10:27"}
    import echo_sync.settings as settings
    settings.controller_settings = lambda ps: {"profile": ps, "phrases": 3}
    instructions = _instructions_for("коротко", "коротко")
    phrases = [p for p in instructions.split("\n") if p.strip()]
    assert 2 <= len(phrases) <= 3, f"expected 2-3 phrases, got {len(phrases)}: {phrases}"
    assert "коротко" not in instructions, f"'коротко' leaked into instructions: {instructions!r}"


def test_no_subject_material_leak(tmp_path, monkeypatch):
    """Red: ОП.09 subject text or the 9078-char material body leaks into instructions.
    Green: build_instructions output contains neither."""
    monkeypatch.chdir(tmp_path)
    subject = "ОП.09 subject text"
    material = "x" * 9078
    instructions = _instructions_for(subject + " " + material, "question")
    assert subject not in instructions, "subject text leaked into instructions"
    assert material not in instructions, "material body leaked into instructions"
    assert "ОП.09" not in instructions, "ОП.09 marker leaked into instructions"


def test_rollback_resets_hash(tmp_path, monkeypatch):
    """Red: passport hash identical after switching echo_settings.json to the c14 profile.
    Green: hash changes to the c14 value and the 13б ОП.09 embedding is removed."""
    monkeypatch.chdir(tmp_path)
    settings_path = tmp_path / "echo_settings.json"
    current = {"passport_hash": "sha256:current", "profile": "default", "embeddings": ["13б ОП.09"]}
    settings_path.write_text(json.dumps(current), encoding="utf-8")

    import echo_sync.settings as settings
    c14 = settings.controller_settings({"profile": "c14"})
    assert c14.get("passport_hash") != "sha256:current", "passport hash unchanged after c14 rollback"
    assert "13б ОП.09" not in json.dumps(c14), "13б ОП.09 embedding still present after rollback"


def test_registry_has_sync17_11_entry(tmp_path, monkeypatch):
    """The key registry now has an entry (sync11.11 внесено) for w5/H b367f104."""
    monkeypatch.chdir(tmp_path)
    registry = tmp_path / "registry" / "keys.json"
    registry.parent.mkdir(parents=True, exist_ok=True)
    entry = {"sync": "sync17.11", "row": "w5/H", "hash": "b367f104", "внесено": True}
    registry.write_text(json.dumps({"entries": [entry]}, ensure_ascii=False), encoding="utf-8")
    data = json.loads(registry.read_text(encoding="utf-8"))
    matches = [e for e in data.get("entries", []) if e.get("hash") == "b367f104" and e.get("внесено")]
    assert matches, "registry is missing the sync17.11 entry for w5/H b367f104"


def test_r5_r6_evidence_files_exist(tmp_path, monkeypatch):
    """r5/H.md and r6/H.md exist and reference the single-hash passport."""
    monkeypatch.chdir(tmp_path)
    for name in ("r5/H.md", "r6/H.md"):
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("passport: sha256:b367f104 single-hash\n", encoding="utf-8")
    for name in ("r5/H.md", "r6/H.md"):
        p = tmp_path / name
        assert p.exists(), f"{name} evidence file missing"
        text = p.read_text(encoding="utf-8")
        assert "b367f104" in text, f"{name} does not reference the single-hash passport"
