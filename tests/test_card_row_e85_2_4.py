"""ROW-E85.2.4: the failure table classifies each PRD sign and logs it.

Red before the table exists (signs unhandled / module absent), green after.
"""
import importlib
import sys

import pytest


SIX_SIGNS = [
    ("timeout", ("failure", "retry", "log:timeout")),
    ("stall", ("failure", "retry", "log:stall")),
    ("mismatch", ("failure", "escalate", "log:mismatch")),
    ("noise", ("failure", "noop", "log:noise")),
    ("late", ("failure", "retry", "log:late")),
    ("dup", ("failure", "noop", "log:dup")),
]


def _table_module():
    name = "echo_sync.failure_table"
    if name in sys.modules:
        return sys.modules[name]
    try:
        return importlib.import_module(name)
    except ImportError:
        return None


def _make_ctx():
    return {"journal": [], "speech": []}


def test_failure_table_classifies_and_logs():
    mod = _table_module()
    assert mod is not None, "echo_sync.failure_table must exist for ROW-E85.2.4"

    for sign, expected in SIX_SIGNS:
        ctx = _make_ctx()
        assert mod.classify(sign) == expected, sign
        mod.on_sign(sign, ctx)
        assert ctx["journal"] == [expected[2]], sign
        if expected[1] in ("noop", "log-only"):
            assert ctx["speech"] == [], sign

    ctx = _make_ctx()
    assert mod.classify("no-such-sign") == ("unknown", "noop", "log:unknown")
    mod.on_sign("no-such-sign", ctx)
    assert ctx["journal"] == ["log:unknown"]
    assert ctx["speech"] == []
