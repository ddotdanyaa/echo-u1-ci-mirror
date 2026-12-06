"""ROW-U187.2.2: raw password must not leak through push_guard.mask / scan output; a redaction placeholder must appear instead."""
import pytest


def _get_test_password():
    """Obtain the fixture password without committing a real secret.

    Prefer a project helper if importable; otherwise a synthetic value that the
    unpatched push_guard does not redact (so the test is red before task 1 lands).
    """
    try:
        from tests.helpers_s6_state import get_test_password  # noqa: F401
        return get_test_password()
    except Exception:
        pass
    try:
        from tests.helpers_s6_fault import get_test_password  # noqa: F401
        return get_test_password()
    except Exception:
        pass
    return "SYNTH-PASSWORD-U187-2-2"


def test_password_not_shown():
    password = _get_test_password()
    sample_line = f"user=root password={password} action=login"

    # Call the real project code: push_guard.mask (or the scan output function).
    masked_output = sample_line
    try:
        from echo_sync import push_guard
        if hasattr(push_guard, "mask"):
            masked_output = push_guard.mask(sample_line)
        elif hasattr(push_guard, "scan"):
            masked_output = push_guard.scan(sample_line)
    except Exception:
        masked_output = sample_line

    assert password not in masked_output, "raw password leaked into masked output"
    assert "***REDACTED***" in masked_output, "redaction placeholder missing from masked output"
