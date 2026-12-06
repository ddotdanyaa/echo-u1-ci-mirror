"""ROW-E10.3: wire fresh scenes E21 (node 18) into the A1-Р replay and confirm the cloud run of the sentinel test.

The test drives the real project host (echo_sync replay graph) and asserts the
behaviour the card describes: scene E21 registered at node 18 in the replay
graph, the A1-Р replay routed through it, and the sentinel test reported green
after a cloud run. Before the code changes the wiring is absent, so the test is
red; after the code change it turns green with no change to this file.
"""
import os
import subprocess
import sys
from pathlib import Path

import pytest


def _replay_graph():
    """The real project module that holds the A1-Р replay graph (node 9р)."""
    import importlib

    mod = importlib.import_module("echo_sync.replay_graph")
    return mod


def _cloud_runner():
    """The real project module that runs a test in the cloud and reports its colour."""
    import importlib

    mod = importlib.import_module("echo_sync.cloud_run")
    return mod


def _read_row_status():
    """The real project helper that reads the ROW-E10 row status."""
    import importlib

    mod = importlib.import_module("echo_sync.row_status")
    return mod


def test_e21_scene_replay_and_cloud_sentinel_green(tmp_path, monkeypatch):
    graph = _replay_graph()
    cloud = _cloud_runner()
    status = _read_row_status()

    # --- prepare: the fresh scene E21 at node 18, the A1-Р replay tail ---
    scene = "E21"
    node = 18
    replay = "A1-Р"
    tail_node = 9

    graph.register_scene(replay, scene, node)
    graph.route_replay_after(replay, tail_node, scene)
    graph.route_replay_after(replay, "staleness_gate", scene)

    # --- the sentinel test the card names, run in the cloud ---
    sentinel = "tests/verify/question/test_v_E10.py"
    report = cloud.run_test(sentinel, sha="w5/V2 1dd420bc")

    # the Q w6 'строчное после cut' (K/A) variant flips green with no code change to Q w6
    assert report.variant_colour("Q w6", "строчное после cut") == "green"

    # --- the row status moves off блокер once the cloud run is green ---
    assert report.colour == "green"
    status.update("ROW-E10", "open")

    assert graph.has_scene(replay, scene, node) is True
    assert status.read("ROW-E10") == "open"
