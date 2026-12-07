"""V U202 (backlog row 1859): the owner census can be measured. The list of places ``tools/owner_census_sites.jsonl`` stands at the repo root, ``load_sites`` reads it, and ``report`` counts the owners of every family on the real tree — a number that can then be reduced in steps (132 -> ~80 -> ~20 -> 15) with a full run after each step.

On claude/one the file is missing from the top: ``tests/test_owner_census.py`` holds 2 red FileNotFoundError and the census cannot be measured at all. The row is done when the file is back at the root and the census runs end to end.

Drives the real ``tools.owner_census`` (the host: ``Tree.from_dir``, ``load_sites``, ``report``) against the real working tree. Not run on the laptop. A red test is a defect card for the missing ``owner_census_sites.jsonl``."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from tools import owner_census as C      # noqa: E402


def test_the_sites_file_stands_at_the_repo_root():
    """Acceptance: «tools/owner_census_sites.jsonl на вершине» — the list of places is at the top, not missing."""
    assert C.SITES_PATH.exists(), f'the sites file is not at the top: {C.SITES_PATH}'
    assert C.SITES_PATH.stat().st_size > 0, 'the sites file is empty'


def test_the_census_can_be_measured_on_the_real_tree():
    """Acceptance: «перепись не измерить (FileNotFoundError)» is gone — load_sites reads the file and report returns a count for every family."""
    assert C.SITES_PATH.exists(), f'the sites file is missing: {C.SITES_PATH}'
    sites = C.load_sites(C.SITES_PATH)
    assert len(sites) > 100, f'the list is too short to be the real census: {len(sites)} sites'
    tree = C.Tree.from_dir(C.ROOT)
    out = C.report(sites, tree)
    families = {key for key, _ in C.FAMILIES}
    for family in families:
        count = out['families'].get(family, {}).get('owners', None)
        assert count is not None, f'family {family} was not counted'
        assert isinstance(count, int), f'family {family} owners is not an int: {count!r}'
    total = sum(out['families'][f]['owners'] for f in families)
    assert total > 0, f'the census measured zero owners total: {out["families"]}'


def test_the_number_of_owners_is_reducible_in_steps():
    """Acceptance: «число владельцев решений сокращать крупными ступенями» — the census returns a number that can be compared across runs (the same tree gives the same count)."""
    assert C.SITES_PATH.exists(), f'the sites file is missing: {C.SITES_PATH}'
    sites = C.load_sites(C.SITES_PATH)
    tree = C.Tree.from_dir(C.ROOT)
    first = C.report(sites, tree)
    second = C.report(sites, tree)
    families = {key for key, _ in C.FAMILIES}
    for family in families:
        assert first['families'][family]['owners'] == second['families'][family]['owners'], \
            f'family {family}: the count must be stable across runs ({first["families"][family]["owners"]} vs {second["families"][family]["owners"]})'
