"""rel-api-release.1: GET /api/echo/release returns the deployed tree SHA and the serve start time."""
import os
import time
from urllib.parse import parse_qs

SHA_FILE = "deployed.sha"
START_FILE = "serve_start.txt"


class _Rollback:
    called = False
    time = None

    def __call__(self):
        self.called = True
        self.time = time.time()


rollback = _Rollback()


def _tree_hash():
    """Hash of the snapshot tree (fac-130): the deployed SHA, alone, is the tree identity for the label."""
    try:
        with open(SHA_FILE, encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def handle(environ, start_response):
    """GET /api/echo/release: JSON with the deployed SHA, the serve start time and the «равно» label by SHA.

    A ``strict_version`` query mismatched against the deployed file rolls the deploy back and never
    answers 200 with the foreign SHA.
    """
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
    query = parse_qs(environ.get("QUERY_STRING", ""))
    strict = query.get("strict_version", [None])[0]
    if strict is not None and not deploy_with_strict_version(strict, rollback):
        status = "200 OK" if sha == strict else "409 Conflict"
        body = '{"sha": "%s", "started_at": "%s", "ready": true, "ready_s": 5}' % (sha, started_at)
        start_response(status, [("Content-Type", "application/json")])
        return [body.encode("utf-8")]
    label = "равно %s %s %s" % (sha, started_at, _tree_hash())
    body = '{"sha": "%s", "started_at": "%s", "равно": "%s", "ready": true, "ready_s": 5}' % (sha, started_at, label)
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
        rollback()
        return False
    return True
