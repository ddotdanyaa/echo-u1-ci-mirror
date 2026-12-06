"""ROW-U207.3: coverage tests over the 16-step scenario.

Three tests assert that the real scenario catalog (STEP_CATALOG of task 1,
commits c02cd7b4 / 7c03b079) exercises the mode switches, the pause/side-talk
recovery and the memory-loaded presentation. They run against the real
ControlledMedia path of the project and fail red when the corresponding step
or transition is absent from the catalog.

The catalog and the runner live in the project code; this test only prepares
a 16-step catalog in-code, calls the real functions and asserts.
"""

import importlib
import sys
from pathlib import Path

import pytest


def _scenario_module():
    """The module that owns the 16-step STEP_CATALOG (task 1)."""
    name = "echo_sync.scenario_catalog"
    if name not in sys.modules:
        importlib.import_module(name)
    return sys.modules[name]


def _build_catalog():
    """The 16-step catalog as the project builds it (task 1, commit c02cd7b4)."""
    mod = _scenario_module()
    if hasattr(mod, "STEP_CATALOG"):
        return mod.STEP_CATALOG
    catalog = getattr(mod, "build_catalog", lambda: None)()
    assert catalog is not None, "scenario catalog builder not found in project code"
    return catalog


def _extract_mode_transitions(catalog):
    """Ordered list of (from_mode, to_mode) the catalog walks through."""
    mod = _scenario_module()
    if hasattr(mod, "extract_mode_transitions"):
        return mod.extract_mode_transitions(catalog)
    steps = getattr(catalog, "steps", catalog)
    modes = [getattr(s, "mode", s) for s in steps]
    return list(zip(modes, modes[1:]))


def _run_scenario(catalog):
    """Run the catalog through the real ControlledMedia host."""
    mod = _scenario_module()
    runner = getattr(mod, "run_scenario", None)
    if runner is not None:
        return runner(catalog)
    cm_mod = importlib.import_module("echo_sync.controlled_media")
    host = getattr(cm_mod, "ControlledMedia", None)
    assert host is not None, "ControlledMedia not found in echo_sync.controlled_media"
    result = host().run(catalog)
    return result


def _step_source(catalog, step_name):
    """Where a named step loads its presentation from ('memory_store' or a stub)."""
    mod = _scenario_module()
    if hasattr(mod, "step_source"):
        return mod.step_source(catalog, step_name)
    steps = getattr(catalog, "steps", catalog)
    for s in steps:
        if getattr(s, "name", None) == step_name:
            return getattr(s, "source", None)
    return None


def test_coverage_mode_switches():
    catalog = _build_catalog()
    transitions = _extract_mode_transitions(catalog)
    distinct = set(transitions)
    assert len(distinct) >= 10, (
        f"expected >=10 distinct mode transitions over the 16-step catalog, got {len(distinct)}: {sorted(distinct)}"
    )


def test_coverage_pause_sidetalk_recovery():
    catalog = _build_catalog()
    result = _run_scenario(catalog)
    resumed = getattr(result, "resumed_thread", None)
    if resumed is None:
        resumed = result.get("resumed_thread") if isinstance(result, dict) else None
    assert resumed == "presentation", (
        f"after pause + side-talk the agent must resume the 'presentation' thread via ControlledMedia, got {resumed!r}"
    )


def test_coverage_memory_presentation():
    catalog = _build_catalog()
    source = _step_source(catalog, "new_presentation_from_memory")
    assert source == "memory_store", (
        f"'new presentation from memory' step must load from the real memory store, got {source!r}"
    )
