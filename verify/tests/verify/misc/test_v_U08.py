import json
import pytest
from pathlib import Path
from tools.harvest import scene_refs

def test_scene_refs_marks_unclear_and_preserves_requirements(tmp_path):
    """Behavior test: ensure the parser correctly identifies 'unclear' marks and keeps requirements."""
    scenes_file = tmp_path / "scenes.json"
    data = {
        "scenes": [
            {"id": "S1", "text": "test", "expected": "ok", "kind": "topic_change", "unclear": True},
            {"id": "S2", "text": "test2", "expected": "ok", "kind": "request_inside_long", "unclear": False}
        ]
    }
    scenes_file.write_text(json.dumps(data))
    
    refs = scene_refs(str(scenes_file))
    
    assert len(refs) == 2
    unclear = [r for r in refs if r.get('unclear')]
    assert len(unclear) == 1
    assert unclear[0]['id'] == 'S1'
    assert refs[0]['kind'] == 'topic_change'
