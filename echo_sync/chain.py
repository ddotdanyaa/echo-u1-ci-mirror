"""Chain requirement predicates (ROW-U180.3.1)."""

from pathlib import Path


def _has_test_mention(test):
    """A resolved test mention: tests/…, *.py, echo_sync/, or ControlledMedia."""
    if not test:
        return False
    return (
        test.startswith("tests/")
        or test.endswith(".py")
        or test.startswith("echo_sync/")
        or test == "ControlledMedia"
    )


def _has_cloud_pass(requirement):
    """Recorded cloud-pass when cloud-gated: a ``cloud_pass`` truthy value on the requirement."""
    if not requirement.get("cloud_gated"):
        return True
    return bool(requirement.get("cloud_pass"))


def has_verifiable_link(r):
    """True only when the requirement carries a non-empty ID, a commit reference, a resolved
    test mention, and — when cloud-gated — a recorded cloud-pass artifact."""
    if not isinstance(r, dict):
        return False
    if not r:
        return False
    rid = r.get("id")
    if not rid:
        return False
    if not r.get("commit"):
        return False
    if not _has_test_mention(r.get("test")):
        return False
    if not _has_cloud_pass(r):
        return False
    return True
