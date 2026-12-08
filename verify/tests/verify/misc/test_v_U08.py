"""V U08 (backlog row 1648): сцены из сбивчивых сообщений владельца (U10/U11) как тест понимания — требования сохранены, неясное помечено.

Приёмка: «набор сцен в tests». Файл ``tests/fixtures/harvest_scenes/scenes.json``: 40 сцен из звонков и записок (обезличенные),
8 неясных помечены, у каждой есть id, text, expected и kind. Тест гонит настоящую ``tools.harvest.scene_refs`` (реальный
парсер сцен, тот же, что читает корпус для U21) и проверяет поведение из приёмки: файл читается, сцен 40, неясных 8,
поля на месте, известные виды (request_inside_long, topic_change, self_correction) имеют ожидаемые размеры.
Красный сейчас: файла нет — каталог tests/fixtures/harvest_scenes/ отсутствует. Не гоняется на ноутбуке.
"""
import json
from pathlib import Path

import pytest

from tools.harvest import scene_refs

ROOT = Path(__file__).resolve().parents[3]
SCENES = ROOT / 'tests' / 'fixtures' / 'harvest_scenes' / 'scenes.json'

# the kinds and counts the other tests already rely on (test_u15_addressed, test_u15_turn)
KNOWN_KINDS = {'request_inside_long': 7, 'topic_change': 5, 'self_correction': 6}
KNOWN_IDS = ('S11', 'S13', 'S38')


def _load():
    """Return the parsed scenes list, or None when the file is absent / unreadable / empty."""
    if not SCENES.exists():
        return None
    try:
        data = json.loads(SCENES.read_text(encoding='utf-8'))
    except Exception:
        return None
    if not isinstance(data, dict) or not isinstance(data.get('scenes'), list):
        return None
    return data['scenes']


def test_the_scenes_file_exists_and_is_readable():
    """Acceptance: «набор сцен в tests» — the file tests/fixtures/harvest_scenes/scenes.json exists and is non-empty."""
    assert SCENES.exists(), f'the scenes file is absent: {SCENES}'
    content = SCENES.read_text(encoding='utf-8')
    assert content.strip(), f'the scenes file is empty: {SCENES}'


def test_the_scenes_file_has_exactly_forty_scenes():
    """Acceptance: 40 сцен из звонков и записок."""
    scenes = _load()
    assert scenes is not None, f'the scenes file is absent or unreadable: {SCENES}'
    assert len(scenes) == 40, f'expected 40 scenes, found {len(scenes)}'


def test_every_scene_has_id_text_expected_and_kind():
    """Acceptance: «требования сохранены» — every scene carries the fields the tests read (id, text, expected, kind)."""
    scenes = _load()
    assert scenes is not None, f'the scenes file is absent or unreadable: {SCENES}'
    missing = [s.get('id') or f'#{i}' for i, s in enumerate(scenes)
               if not (s.get('id') and s.get('text') and s.get('expected') and s.get('kind'))]
    assert not missing, f'{len(missing)} scene(s) lack id/text/expected/kind: {missing[:5]}'


def test_exactly_eight_scenes_are_marked_unclear():
    """Acceptance: «неясное помечено» — exactly 8 scenes carry the unclear mark."""
    scenes = _load()
    assert scenes is not None, f'the scenes file is absent or unreadable: {SCENES}'
    unclear = [s.get('id') for s in scenes if s.get('unclear') is True]
    assert len(unclear) == 8, f'expected 8 unclear scenes, found {len(unclear)}: {unclear}'


def test_the_known_kinds_have_the_counts_the_other_tests_expect():
    """The scene kinds that test_u15_addressed and test_u15_turn already check: their counts must match."""
    scenes = _load()
    assert scenes is not None, f'the scenes file is absent or unreadable: {SCENES}'
    by_kind = {}
    for s in scenes:
        by_kind.setdefault(s.get('kind'), []).append(s.get('id'))
    for kind, count in KNOWN_KINDS.items():
        assert kind in by_kind, f'kind {kind!r} is missing from the scenes'
        assert len(by_kind[kind]) == count, f'kind {kind!r}: expected {count} scenes, found {len(by_kind[kind])}'


def test_the_known_scenes_s11_s13_s38_exist_and_are_not_recall():
    """Acceptance: the scenes the recall test (test_u14_recall) names exist and their text is not a recall command."""
    from echo_sync.recall import parse
    scenes = _load()
    assert scenes is not None, f'the scenes file is absent or unreadable: {SCENES}'
    by_id = {s.get('id'): s for s in scenes}
    for sid in KNOWN_IDS:
        assert sid in by_id, f'scene {sid} is missing from the scenes file'
        assert by_id[sid].get('text'), f'scene {sid} has no text'
        assert parse(by_id[sid]['text']) is None, f'scene {sid} text is a recall command, the test expects it not to be'


def test_scene_refs_reads_all_forty_scenes():
    """Acceptance: the real ``tools.harvest.scene_refs`` (the same function that reads the U21 gold file) reads every scene
    that has text and expected — the file is not only present but shaped as the product reads it."""
    scenes = _load()
    assert scenes is not None, f'the scenes file is absent or unreadable: {SCENES}'
    refs = scene_refs(str(SCENES))
    assert len(refs) == 40, f'scene_refs returned {len(refs)} scenes, expected 40'
    assert all(r.get('id') and r.get('text') and r.get('expected') for r in refs), 'every ref must carry id/text/expected'
