"""ROW-E40.3.3: the material_outside_hold scene returns material to thought.

RED before the subtask-2 fix (KeyError / assertion failure on ``material``),
GREEN after (``material`` present and the return-to-thought marker present).
"""
import json
import os
from pathlib import Path

import pytest


def test_corpus_scene_material_return(tmp_path, monkeypatch):
    """run_corpus on the single material_outside_hold scene (corpus I3) yields a
    profile JSON with a non-null ``material`` key and a return-to-thought marker
    in the transcript. No WAVs are generated."""
    from echo_sync import corpus_runner

    scenarios = tmp_path / "scenarios_m1.json"
    scene = {
        "id": "material_outside_hold",
        "corpus": "I3",
        "turns": [
            {"role": "user", "text": "what is the material outside the hold"},
            {"role": "assistant", "text": "the material returns to thought"},
        ],
    }
    scenarios.write_text(json.dumps({"scenes": [scene]}, ensure_ascii=False), encoding="utf-8")

    corpus_dir = tmp_path / "corpus_i3"
    corpus_dir.mkdir()
    (corpus_dir / "I3.json").write_text(
        json.dumps({"id": "I3", "scenes": ["material_outside_hold"]}, ensure_ascii=False),
        encoding="utf-8",
    )

    profile = corpus_runner.run_corpus(
        f"{scenarios}::material_outside_hold",
        corpus="I3",
        corpus_dir=str(corpus_dir),
        generate_wavs=False,
    )

    assert isinstance(profile, dict)
    assert "material" in profile
    assert profile["material"] is not None
    assert "return_to_thought" in profile.get("transcript", "")
