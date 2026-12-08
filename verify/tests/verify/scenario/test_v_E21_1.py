"""V E21.1 (backlog 1303): the topic axis — five areas, at least four scenes with one per area, adaptivity by answer length.

Drives the real echo_sync.corpus.Corpus and echo_sync.status. The acceptance:
the corpus must return real scenes (files) for each of the five areas of
раздел 3.3, at least 4 scenes total with at least one per area, and the
status flag e21_1_ok must flip true only on real content — not on the
placeholder scene the stub invents when a folder is empty.
"""
from echo_sync.corpus import Corpus
from echo_sync.status import status

AREAS = [
    "быт и общие знания",
    "наука и техника",
    "история и гуманитарное",
    "право, экономика, бухгалтерия",
    "работа и совещания",
]


def test_E21_1_four_scenes_one_per_area():
    """Acceptance: at least 4 scenes across the areas, at least one per area, none zero, and no placeholder stub scenes."""
    c = Corpus(root="/non/existent/path")
    total = 0
    for area in AREAS:
        scenes = c.load(area)
        assert len(scenes) >= 1, f"area {area!r} has zero scenes"
        for scene in scenes:
            assert scene != f"{area}/scene_1", f"area {area!r}: stub placeholder {scene!r}"
        total += len(scenes)
    assert total >= 4, f"only {total} scenes total, need at least 4"


def test_E21_1_status_ok_only_on_real_corpus():
    """Acceptance: status().e21_1_ok flips true only when real scenes are loaded."""
    st = status()
    st.e21_1_ok = False
    c = Corpus(root="/non/existent/path")
    for area in AREAS:
        c.load(area)
    assert st.e21_1_ok is False, (
        "status().e21_1_ok is true but only stub placeholder scenes were loaded"
    )
