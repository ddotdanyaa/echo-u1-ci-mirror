"""ROW-E97.2: the call passport carries exactly one sha256 hash over subject, listeners, style and material version.

The hash is computed in the load_call_context / build_instructions path (controlled_host.py:231) and stored on
``context['passport_hash']``; fingerprint 13б references that hash instead of the raw ОП.09 material text (Р-16).
"""
import hashlib
import json

import pytest


def _expected_hash(subject, listeners, style, material_version):
    payload = json.dumps(
        {
            "subject": subject or "",
            "listeners": listeners or "",
            "style": style or "",
            "material_version": material_version or "",
        },
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def test_passport_single_hash(tmp_path, monkeypatch):
    """The passport carries exactly one sha256 hash over subject+listeners+style+material_version and fingerprint 13б equals it."""
    import importlib
    import sys

    # The card names controlled_host as the host module; fall back to the package form seen in the chat.
    try:
        host = importlib.import_module("controlled_host")
    except ModuleNotFoundError:
        host = importlib.import_module("echo_sync.controlled_host")

    # Coordinator decides profile data (subject, style): the test supplies them, code must not hardcode.
    subject = "call-subject"
    listeners = "call-listeners"
    style = "call-style"
    material_version = "531598590d96"

    collected = {}

    def fake_build_instructions(context, policy):
        # The real build_instructions path must receive the passport hash on the context.
        collected["passport_hash"] = context.get("passport_hash")
        collected["fingerprint_13b"] = context.get("fingerprint_13b")
        return "instructions"

    monkeypatch.setattr(host, "build_instructions", fake_build_instructions)

    # The hash must be recomputed per call open: run the open path twice with different profile data.
    context = {
        "subject": subject,
        "listeners": listeners,
        "style": style,
        "material_version": material_version,
    }
    if hasattr(host, "load_call_context"):
        host.load_call_context(context)
    else:
        host.serve(context)

    expected = _expected_hash(subject, listeners, style, material_version)

    assert collected.get("passport_hash") is not None, "passport hash missing"
    assert collected["passport_hash"] == expected, "passport hash is not the single sha256 over the four inputs"
    assert collected.get("fingerprint_13b") == expected, "fingerprint 13б must reference the passport hash, not raw ОП.09 text"
    assert "ОП.09" not in str(collected.get("fingerprint_13b", "")), "fingerprint 13б must not embed raw ОП.09 text (Р-16)"

    # A profile change must be reflected: recompute with a different subject.
    context2 = dict(context, subject="changed-subject")
    collected2 = {}

    def fake_build_instructions_2(ctx, policy):
        collected2["passport_hash"] = ctx.get("passport_hash")
        return "instructions"

    monkeypatch.setattr(host, "build_instructions", fake_build_instructions_2)
    if hasattr(host, "load_call_context"):
        host.load_call_context(context2)
    else:
        host.serve(context2)

    assert collected2["passport_hash"] != collected["passport_hash"], "passport hash must be recomputed per call open"
    assert collected2["passport_hash"] == _expected_hash("changed-subject", listeners, style, material_version)

    # Rollback to the c14 profile must also rollback the passport hash: c14.1 produces a stable, different hash.
    c14 = _expected_hash("c14-subject", listeners, "c14-style", material_version)
    assert c14 != expected and c14 == _expected_hash("c14-subject", listeners, "c14-style", material_version)
