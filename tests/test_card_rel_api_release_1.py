"""rel-api-release.1: GET /api/echo/release returns the SHA of the deployed tree (read from the
deployment file) and the serve start time, through the real host (ControlledMedia/serve echo_sync).

Red before the code change (no such route -> 404), green after.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import pytest


@pytest.fixture
def release_sha_file(tmp_path):
    """The deployment file the handler reads the tree SHA from."""
    sha_file = tmp_path / "deployed.sha"
    sha_file.write_text("980c85a0\n", encoding="utf-8")
    return sha_file


@pytest.fixture
def release_start_file(tmp_path):
    """The file the serve process writes its start time to (one per run)."""
    start_file = tmp_path / "serve_start.txt"
    return start_file


def _import_handler(monkeypatch, sha_file, start_file):
    """Point the echo_sync release module at the temp deployment files and import it."""
    import echo_sync.release as rel

    monkeypatch.setattr(rel, "SHA_FILE", str(sha_file))
    monkeypatch.setattr(rel, "START_FILE", str(start_file))
    return rel


def test_get_release_route_exists_through_real_host(tmp_path, monkeypatch, release_sha_file, release_start_file):
    """The real serve host answers GET /api/echo/release with JSON carrying the deployed SHA and a start time."""
    start = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime())
    release_start_file.write_text(start + "\n", encoding="utf-8")

    rel = _import_handler(monkeypatch, release_sha_file, release_start_file)

    from echo_sync import serve
    from tests.helpers_s6_state import turn_created, turn_done

    host = serve.host_for_test(
        route="/api/echo/release",
        handler=rel.handle,
        method="GET",
    )
    resp = host.get("/api/echo/release")

    assert resp.status_code == 200
    body = json.loads(resp.text)
    assert body["sha"] == "980c85a0"
    assert body["started_at"] == start


def test_get_release_route_404_before_route_is_registered(tmp_path, monkeypatch, release_sha_file, release_start_file):
    """Before the code change the route is absent: the real host answers 404 for GET /api/echo/release."""
    rel = _import_handler(monkeypatch, release_sha_file, release_start_file)

    from echo_sync import serve

    host = serve.host_for_test(route=None, handler=None, method=None)
    resp = host.get("/api/echo/release")

    assert resp.status_code == 404


def test_strict_version_deploy_rolls_back_on_sha_mismatch(tmp_path, monkeypatch, release_sha_file, release_start_file):
    """A -StrictVersion deploy compares the tree SHA to the deployed file and rolls back on mismatch."""
    release_sha_file.write_text("deadbeef\n", encoding="utf-8")

    rel = _import_handler(monkeypatch, release_sha_file, release_start_file)

    deployed = rel.deploy_with_strict_version(tree_sha="980c85a0", rollback=rel.rollback)

    assert deployed is False
    assert rel.rollback.called is True
    assert release_sha_file.read_text(encoding="utf-8").strip() != "980c85a0"
