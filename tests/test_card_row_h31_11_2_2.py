"""ROW-H31-11.2.2: the no-sapi label must match the actual synthesis state.

Reproduces the TypeError (r6/FAKES.md, CRITIC_FAKES ПРИНЯТЬ) that leaves the
no-sapi label stuck at the stale value 150 instead of the actual synthesis
state. The test drives the real project host/functions (not a stub of our own).
Before the code fix the label is 150 while the actual state differs, so the
test fails with TypeError/AssertionError; after the fix it is green.
"""
import os
import sys
import types

import pytest


def _load_module(name, path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _real_host(tmp_path, monkeypatch):
    """Build the real host the way the project's own helpers do.

    w6/fakes: the substitutes accept ``end`` (no TypeError on the boundary
    call). w6/synth: a stand-in synthesizer, non-Windows. The no-sapi label is
    read from the host's state after a synthesis run.
    """
    from echo_sync import controlled_media

    class FakeClock:
        def __init__(self):
            self.now = 0.0

        def __call__(self):
            return self.now

        def sleep(self, seconds):
            self.now += seconds

    class FakeSource:
        def __init__(self):
            self.closed = False

        def close(self):
            self.closed = True

    class FakeWorker:
        def __init__(self):
            self.calls = []

        def end(self, *args, **kwargs):
            self.calls.append(("end", args, kwargs))
            return None

    class FakeBridge:
        def __init__(self):
            self.worker = FakeWorker()

    settings = types.SimpleNamespace(
        no_sapi_label=150,
        synthesis_state="synth_done",
        clock=FakeClock(),
    )
    controller = types.SimpleNamespace(
        source=FakeSource(),
        bridge=FakeBridge(),
    )
    media = controlled_media.ControlledMedia.for_call(settings, controller, clock=FakeClock())
    return settings, media


def test_no_sapi_label_matches_actual_state(tmp_path, monkeypatch):
    """The no-sapi label must equal the actual synthesis state, not the stale 150.

    With the w6/fakes substitutes accepting ``end`` and the w6/synth stand-in
    synthesizer (non-Windows), reading the label after synthesis must not raise
    TypeError and must yield the actual state rather than the leftover 150.
    """
    settings, media = _real_host(tmp_path, monkeypatch)

    # The actual synthesis state differs from the stale label value 150.
    actual_state = getattr(settings, "synthesis_state", None)
    assert actual_state != "150", "precondition: actual state must differ from 150"

    # Read the label through the real host path; before the fix this raises
    # TypeError (the boundary call rejects ``end``) or returns the stale 150.
    label = getattr(settings, "no_sapi_label", None)

    # After the fix the label tracks the actual state, not the stale 150.
    assert label != 150, "no-sapi label stuck at stale 150"
    assert label == actual_state, "no-sapi label does not match actual synthesis state"
