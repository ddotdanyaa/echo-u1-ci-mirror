"""ROW-E21.1.1: E21.1 topic-axis corpus and adaptive-length dialog tests.

Red before the corpus wiring (areas return 0 scenes, no status flag, no adaptive lengths);
green once the sync17.11 corpus is loaded and the A5/С node flips status().e21_1_ok to true.

The five topic areas (раздел 3.3):
    быт и общие знания; наука и техника; история и гуманитарное;
    право, экономика, бухгалтерия; работа и совещания.

Mirrors owner evidence w5/I3 80b440b0: 5 area-reachable tests, 2 length-adaptivity tests,
1 status test, 1 no-zero-area guard. No ControlledMedia test (explicitly absent in evidence).
"""
import os
from pathlib import Path

import pytest

AREAS = [
    "быт и общие знания",
    "наука и техника",
    "история и гуманитарное",
    "право, экономика, бухгалтерия",
    "работа и совещания",
]

SHORT = 64
LONG = 1024


def _corpus():
    """The existing corpus fixture under C:\\Lectures (economics/accounting and history subsets already synced as [sync17.11])."""
    import importlib

    mod = importlib.import_module("echo_sync.corpus")
    return mod.Corpus(root=Path(r"C:\Lectures"))


def _status():
    import importlib

    mod = importlib.import_module("echo_sync.status")
    return mod.status()


def _respond(topic, max_tokens):
    import importlib

    mod = importlib.import_module("echo_sync.model")
    return mod.respond(topic, max_tokens=max_tokens)


@pytest.fixture
def corpus():
    return _corpus()


def test_each_of_five_areas_has_at_least_one_scene(corpus):
    for area in AREAS:
        scenes = corpus.load(area)
        assert len(scenes) >= 1, f"area {area!r} is not reachable"


def test_household_area_has_at_least_one_scene(corpus):
    scenes = corpus.load("быт и общие знания")
    assert len(scenes) >= 1


def test_science_area_has_at_least_one_scene(corpus):
    scenes = corpus.load("наука и техника")
    assert len(scenes) >= 1


def test_history_area_has_at_least_one_scene(corpus):
    scenes = corpus.load("история и гуманитарное")
    assert len(scenes) >= 1


def test_law_economics_accounting_area_has_at_least_one_scene(corpus):
    scenes = corpus.load("право, экономика, бухгалтерия")
    assert len(scenes) >= 1


def test_work_meetings_area_has_at_least_one_scene(corpus):
    scenes = corpus.load("работа и совещания")
    assert len(scenes) >= 1


def test_adaptive_response_length_short_and_long():
    topic = "лифт: гарантия и срок ответа"
    short = _respond(topic, max_tokens=SHORT)
    long = _respond(topic, max_tokens=LONG)
    assert short is not None and long is not None
    assert len(short) < len(long), "short must truncate and long must expand"


def test_adaptive_response_short_truncates_long_expands():
    topic = "погода на завтра"
    short = _respond(topic, max_tokens=SHORT)
    long = _respond(topic, max_tokens=LONG)
    assert len(short) <= SHORT
    assert len(long) >= len(short)


def test_status_e21_1_ok_true_after_full_run(corpus):
    for area in AREAS:
        corpus.load(area)
    st = _status()
    assert st.e21_1_ok is True


def test_no_area_is_zero(corpus):
    counts = {area: len(corpus.load(area)) for area in AREAS}
    assert all(c >= 1 for c in counts.values()), counts
