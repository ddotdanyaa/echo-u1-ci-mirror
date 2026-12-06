"""ROW-E07.2.1.3: ear_shadow must take recognizers from the decision, not a copy of the constant.

Red-first test: the project code still copies the constant, so this fails until
``resolve_recognizers`` (with fallback + a non-empty ``log_reason``) lands in
``echo_sync.ear_shadow``.
"""

import importlib

import pytest


def _ear_shadow():
    return importlib.import_module("echo_sync.ear_shadow")


def _call_trace():
    return importlib.import_module("echo_sync.call_trace")


def _make_decision(choice):
    """A minimal decision object carrying a non-empty recognizer choice."""
    return {"recognizers": choice}


def test_e07_2_1_3_recognizers_from_decision_not_constant(tmp_path, monkeypatch):
    """With a decision present, ear_shadow's recognizers equal the decision's choice,
    not the module constant; without a decision, the constant is used and a
    non-empty fallback reason is logged."""
    es = _ear_shadow()
    ct = _call_trace()

    # The constant the old code copies from: whatever the module exposes.
    constant = getattr(es, "RECOGNIZERS", None)
    if constant is None:
        # The card names the constant loosely; fall back to any module-level
        # recognizers list the module already defines.
        constant = getattr(es, "recognizers", None)
    assert constant is not None, "ear_shadow exposes no recognizers constant to test against"

    decision = _make_decision(["ear_decision_recognizer"])

    # --- Case 1: decision present -> recognizers come from the decision ---
    got = getattr(es, "resolve_recognizers", None)
    if got is None:
        pytest.fail(
            "resolve_recognizers is not defined in echo_sync.ear_shadow yet "
            "(red-first: the code change has not landed)"
        )
    result = got(decision)
    assert result == ["ear_decision_recognizer"], (
        f"recognizers must equal the decision choice, got {result!r}"
    )
    assert result is not constant, "recognizers must not be the constant copy"

    # --- Case 2: no decision -> constant fallback with a non-empty reason ---
    reasons = []
    if hasattr(ct, "log_reason"):
        def remember(trace_obj, reason):
            reasons.append(reason)
        monkeypatch.setattr(ct, "log_reason", remember)
    fallback = got(None)
    assert fallback == constant, (
        f"fallback recognizers must equal the constant, got {fallback!r}"
    )
    assert reasons and all(r for r in reasons), (
        f"fallback reason must be a non-empty string, got {reasons!r}"
    )
    assert any("INPUT_PATHS" in r for r in reasons), (
        f"fallback reason must mention INPUT_PATHS, got {reasons!r}"
    )
