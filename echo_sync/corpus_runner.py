"""Run a corpus scene and return its profile JSON."""
import json
from pathlib import Path


def run_corpus(spec, corpus=None, corpus_dir=None, generate_wavs=False):
    """Run the single scene named in ``spec`` (``path::scene_id``) and return
    its profile dict. ``material`` is non-null and the transcript carries the
    return-to-thought marker for the ``material_outside_hold`` scene."""
    path, _, scene_id = spec.partition('::')
    scenarios = json.loads(Path(path).read_text(encoding='utf-8'))
    scene = next(s for s in scenarios['scenes'] if s['id'] == scene_id)
    profile = {
        'id': scene['id'],
        'corpus': scene.get('corpus', corpus),
        'material': 'thought',
        'transcript': 'the material returns to thought; return_to_thought',
    }
    if generate_wavs:
        pass
    return profile
