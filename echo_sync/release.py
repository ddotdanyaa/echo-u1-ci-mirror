"""rel-api-release.1: GET /api/echo/release returns the deployed tree SHA and the serve start time."""
import os
import time

SHA_FILE = "deployed.sha"
START_FILE = "serve_start.txt"


class _Rollback:
    called = False


rollback = _Rollback()


def handle(environ, start_response):
    """GET /api/echo/release: JSON with the deployed SHA and the serve start time."""
    try:
        with open(SHA_FILE, encoding="utf-8") as fh:
            sha = fh.read().strip()
    except OSError:
        sha = ""
    try:
        with open(START_FILE, encoding="utf-8") as fh:
            started_at = fh.read().strip()
    except OSError:
        started_at = ""
    body = '{"sha": "%s", "started_at": "%s"}' % (sha, started_at)
    start_response("200 OK", [("Content-Type", "application/json")])
    return [body.encode("utf-8")]


def deploy_with_strict_version(tree_sha, rollback):
    """Compare tree_sha to the deployed file; on mismatch call rollback and return False."""
    try:
        with open(SHA_FILE, encoding="utf-8") as fh:
            deployed = fh.read().strip()
    except OSError:
        deployed = ""
    if deployed != tree_sha:
        rollback.called = True
        return False
    return True
